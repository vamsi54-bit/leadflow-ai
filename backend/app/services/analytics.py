"""Date-ranged analytics computed from the same rows the workspace shows.

No metric is stored or fabricated. Each query is scoped to the organization and
resolves date ranges in the organization's timezone before comparing UTC
instants.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.database.types import utcnow
from app.models.enums import FollowUpStatus, LeadSource, LeadStatus
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.schemas.analytics import (
    AnalyticsOverview,
    AnalyticsPeriod,
    BreakdownItem,
    BreakdownResponse,
    FollowUpAnalytics,
    FollowUpPoint,
    TimeseriesPoint,
    TimeseriesResponse,
)
from app.services.timeframes import (
    assert_bucket_limit,
    bucket_start,
    bucket_starts,
    date_bounds,
    local_date,
    org_zone,
    percent,
)

DEFAULT_RANGE_DAYS = 30


def _resolve_range(
    from_: date | None, to: date | None, timezone_name: str
) -> tuple[AnalyticsPeriod, datetime, datetime]:
    zone = org_zone(timezone_name)
    today = utcnow().astimezone(zone).date()
    if to is None:
        to = today
    if from_ is None:
        from_ = to - timedelta(days=DEFAULT_RANGE_DAYS - 1)
    if from_ > to:
        raise BadRequestError("'from' must be on or before 'to'.")
    start, end = date_bounds(from_, to, zone)
    return (
        AnalyticsPeriod(from_=from_, to=to, timezone=str(zone)),
        start,
        end,
    )


def _count(db: Session, stmt) -> int:  # type: ignore[no-untyped-def]
    return int(db.scalar(stmt) or 0)


def _lead_total(db: Session, organization_id: UUID) -> int:
    return _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.status != LeadStatus.ARCHIVED.value,
        ),
    )


def overview(
    db: Session,
    organization_id: UUID,
    *,
    from_: date | None,
    to: date | None,
    timezone_name: str,
) -> AnalyticsOverview:
    period, start, end = _resolve_range(from_, to, timezone_name)

    total_leads = _lead_total(db, organization_id)
    converted_all = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.status == LeadStatus.CONVERTED.value,
        ),
    )
    enquiries = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= start,
            Lead.created_at < end,
        ),
    )
    converted_in_period = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.converted_at >= start,
            Lead.converted_at < end,
        ),
    )
    cohort_converted = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= start,
            Lead.created_at < end,
            Lead.status == LeadStatus.CONVERTED.value,
        ),
    )

    now = utcnow()
    completed = _count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.due_at >= start,
            FollowUp.due_at < end,
            FollowUp.status == FollowUpStatus.COMPLETED.value,
        ),
    )
    cancelled = _count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.due_at >= start,
            FollowUp.due_at < end,
            FollowUp.status == FollowUpStatus.CANCELLED.value,
        ),
    )
    overdue_open = _count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.due_at >= start,
            FollowUp.due_at < end,
            FollowUp.due_at < now,
            FollowUp.status == FollowUpStatus.PENDING.value,
        ),
    )
    completion_denominator = completed + cancelled + overdue_open

    lead_rows = db.execute(
        select(Lead.id, Lead.created_at).where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= start,
            Lead.created_at < end,
        )
    ).all()
    first_follow_up: dict[UUID, datetime] = {}
    if lead_rows:
        first_rows = db.execute(
            select(FollowUp.lead_id, func.min(FollowUp.created_at))
            .where(FollowUp.lead_id.in_([lead_id for lead_id, _ in lead_rows]))
            .group_by(FollowUp.lead_id)
        ).all()
        first_follow_up = {
            lead_id: created_at
            for lead_id, created_at in first_rows
            if created_at is not None
        }
    gaps = [
        (first_follow_up[lead_id] - lead_created).total_seconds() / 3600
        for lead_id, lead_created in lead_rows
        if lead_id in first_follow_up
    ]
    avg_hours = round(sum(gaps) / len(gaps), 1) if gaps else None

    return AnalyticsOverview(
        period=period,
        total_leads=total_leads,
        enquiries_in_period=enquiries,
        converted_in_period=converted_in_period,
        conversion_rate_all_time=percent(converted_all, total_leads),
        cohort_conversion_rate=percent(cohort_converted, enquiries),
        follow_up_completion_rate=percent(completed, completion_denominator),
        avg_time_to_first_follow_up_hours=avg_hours,
    )


def timeseries(
    db: Session,
    organization_id: UUID,
    *,
    from_: date | None,
    to: date | None,
    interval: str,
    timezone_name: str,
) -> TimeseriesResponse:
    period, start, end = _resolve_range(from_, to, timezone_name)
    zone = org_zone(timezone_name)
    starts = bucket_starts(period.from_, period.to, interval)
    assert_bucket_limit(starts)
    created: dict[date, int] = {bucket: 0 for bucket in starts}
    converted: dict[date, int] = {bucket: 0 for bucket in starts}

    rows = db.execute(
        select(Lead.created_at, Lead.status).where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= start,
            Lead.created_at < end,
        )
    ).all()
    for created_at, status in rows:
        key = bucket_start(local_date(created_at, zone), interval)
        if key not in created:
            continue
        created[key] += 1
        if status == LeadStatus.CONVERTED.value:
            converted[key] += 1

    return TimeseriesResponse(
        interval=interval,  # type: ignore[arg-type]
        points=[
            TimeseriesPoint(
                bucket_start=bucket,
                created=created[bucket],
                converted=converted[bucket],
            )
            for bucket in starts
        ],
    )


def _status_label(value: str) -> str:
    return value.replace("_", " ").title()


def _source_label(value: str) -> str:
    labels = {
        LeadSource.WEBSITE_FORM.value: "Website form",
        LeadSource.WALK_IN.value: "Walk-in",
        LeadSource.OTHER.value: "Other",
    }
    return labels.get(value, value.replace("_", " ").title())


def breakdown(
    db: Session,
    organization_id: UUID,
    *,
    from_: date | None,
    to: date | None,
    dimension: str,
    timezone_name: str,
) -> BreakdownResponse:
    period, start, end = _resolve_range(from_, to, timezone_name)

    if dimension == "status":
        rows = db.execute(
            select(Lead.status, func.count())
            .where(
                Lead.organization_id == organization_id,
                Lead.deleted_at.is_(None),
            )
            .group_by(Lead.status)
        ).all()
        total = sum(int(count) for _, count in rows)
        counts = {str(status): int(count) for status, count in rows}
        ordered = [
            status.value
            for status in LeadStatus
            if counts.get(status.value, 0) > 0
        ]
        return BreakdownResponse(
            dimension="status",
            items=[
                BreakdownItem(
                    key=key,
                    label=_status_label(key),
                    count=counts[key],
                    percent=percent(counts[key], total),
                )
                for key in ordered
            ],
        )

    if dimension == "source":
        rows = db.execute(
            select(Lead.source, func.count())
            .where(
                Lead.organization_id == organization_id,
                Lead.deleted_at.is_(None),
                Lead.created_at >= start,
                Lead.created_at < end,
            )
            .group_by(Lead.source)
        ).all()
        total = sum(int(count) for _, count in rows)
        ordered_rows = sorted(rows, key=lambda row: (-int(row[1]), str(row[0])))
        return BreakdownResponse(
            dimension="source",
            items=[
                BreakdownItem(
                    key=str(source),
                    label=_source_label(str(source)),
                    count=int(count),
                    percent=percent(int(count), total),
                )
                for source, count in ordered_rows
                if int(count) > 0
            ],
        )

    courses = db.scalars(
        select(Lead.course_interest).where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= start,
            Lead.created_at < end,
        )
    ).all()
    counter: Counter[str] = Counter()
    for value in courses:
        label = (value or "").strip() or "Unspecified"
        counter[label] += 1
    total = sum(counter.values())
    top = counter.most_common(8)
    items = [
        BreakdownItem(
            key=label,
            label=label,
            count=count,
            percent=percent(count, total),
        )
        for label, count in top
    ]
    remainder = total - sum(count for _, count in top)
    if remainder > 0:
        items.append(
            BreakdownItem(
                key="other",
                label="Other",
                count=remainder,
                percent=percent(remainder, total),
            )
        )
    return BreakdownResponse(dimension="course", items=items)


def _interval_for_span(span_days: int) -> str:
    if span_days <= 92:
        return "day"
    if span_days <= 730:
        return "week"
    return "month"


def follow_ups(
    db: Session,
    organization_id: UUID,
    *,
    from_: date | None,
    to: date | None,
    timezone_name: str,
) -> FollowUpAnalytics:
    period, start, end = _resolve_range(from_, to, timezone_name)
    zone = org_zone(timezone_name)
    interval = _interval_for_span((period.to - period.from_).days + 1)
    starts = bucket_starts(period.from_, period.to, interval)
    assert_bucket_limit(starts)
    completed_points: dict[date, int] = {bucket: 0 for bucket in starts}
    overdue_points: dict[date, int] = {bucket: 0 for bucket in starts}

    rows = db.execute(
        select(FollowUp.status, FollowUp.due_at)
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.due_at >= start,
            FollowUp.due_at < end,
        )
    ).all()

    now = utcnow()
    completed = 0
    cancelled = 0
    overdue_open = 0
    pending_open = 0
    for status, due_at in rows:
        key = bucket_start(local_date(due_at, zone), interval)
        if status == FollowUpStatus.COMPLETED.value:
            completed += 1
            if key in completed_points:
                completed_points[key] += 1
        elif status == FollowUpStatus.CANCELLED.value:
            cancelled += 1
        elif status == FollowUpStatus.PENDING.value:
            if due_at < now:
                overdue_open += 1
                if key in overdue_points:
                    overdue_points[key] += 1
            else:
                pending_open += 1

    denominator = completed + cancelled + overdue_open
    return FollowUpAnalytics(
        completed=completed,
        cancelled=cancelled,
        overdue_open=overdue_open,
        pending_open=pending_open,
        completion_rate=percent(completed, denominator),
        points=[
            FollowUpPoint(
                bucket_start=bucket,
                completed=completed_points[bucket],
                overdue=overdue_points[bucket],
            )
            for bucket in starts
        ],
    )


__all__ = ["breakdown", "follow_ups", "overview", "timeseries"]
