"""Dashboard reads derived directly from leads, follow-ups and activity."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BadRequestError
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.enums import FollowUpStatus, LeadStatus
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.schemas.activity import ActivityRead
from app.schemas.dashboard import (
    DashboardPeriod,
    DashboardSummary,
    SourcePoint,
    SourcesResponse,
    TrendPoint,
    TrendsResponse,
)
from app.schemas.follow_up import FollowUpRead
from app.services.follow_ups import to_follow_up_read
from app.services.leads import to_activity_read
from app.services.timeframes import (
    bucket_starts,
    date_bounds,
    local_date,
    org_zone,
    percent,
)

ALLOWED_DAYS = {7, 30, 90}


def _period(days: int, timezone_name: str) -> tuple[DashboardPeriod, datetime, datetime]:
    if days not in ALLOWED_DAYS:
        raise BadRequestError("days must be one of 7, 30 or 90.")
    zone = org_zone(timezone_name)
    today = utcnow().astimezone(zone).date()
    from_ = today - timedelta(days=days - 1)
    start, end = date_bounds(from_, today, zone)
    return (
        DashboardPeriod(from_=from_, to=today, days=days, timezone=str(zone)),
        start,
        end,
    )


def _count(db: Session, stmt) -> int:  # type: ignore[no-untyped-def]
    return int(db.scalar(stmt) or 0)


def summary(
    db: Session, organization_id: UUID, *, days: int, timezone_name: str
) -> DashboardSummary:
    period, start, end = _period(days, timezone_name)
    zone = org_zone(timezone_name)
    today = period.to
    start_today = datetime.combine(today, time.min, tzinfo=zone).astimezone(UTC)
    end_today = start_today + timedelta(days=1)

    total_leads = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.status != LeadStatus.ARCHIVED.value,
        ),
    )
    converted_leads = _count(
        db,
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.status == LeadStatus.CONVERTED.value,
        ),
    )
    new_leads = _count(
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
    follow_ups_due = _count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.status == FollowUpStatus.PENDING.value,
            FollowUp.due_at < end_today,
        ),
    )
    follow_ups_overdue = _count(
        db,
        select(func.count())
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.status == FollowUpStatus.PENDING.value,
            FollowUp.due_at < start_today,
        ),
    )

    return DashboardSummary(
        total_leads=total_leads,
        new_leads=new_leads,
        follow_ups_due=follow_ups_due,
        follow_ups_overdue=follow_ups_overdue,
        converted_leads=converted_leads,
        conversion_rate=percent(converted_leads, total_leads),
        period=period,
    )


def trends(
    db: Session, organization_id: UUID, *, days: int, timezone_name: str
) -> TrendsResponse:
    period, start, end = _period(days, timezone_name)
    zone = org_zone(timezone_name)
    starts = bucket_starts(period.from_, period.to, "day")
    created: dict[object, int] = {bucket: 0 for bucket in starts}
    converted: dict[object, int] = {bucket: 0 for bucket in starts}

    rows = db.execute(
        select(Lead.created_at, Lead.status).where(
            Lead.organization_id == organization_id,
            Lead.created_at >= start,
            Lead.created_at < end,
        )
    ).all()
    for created_at, status in rows:
        key = local_date(created_at, zone)
        if key not in created:
            continue
        created[key] += 1
        if status == LeadStatus.CONVERTED.value:
            converted[key] += 1

    return TrendsResponse(
        points=[
            TrendPoint(date=bucket, created=created[bucket], converted=converted[bucket])
            for bucket in starts
        ]
    )


def sources(
    db: Session, organization_id: UUID, *, days: int, timezone_name: str
) -> SourcesResponse:
    period, start, end = _period(days, timezone_name)
    rows = db.execute(
        select(Lead.source, func.count())
        .where(
            Lead.organization_id == organization_id,
            Lead.created_at >= start,
            Lead.created_at < end,
        )
        .group_by(Lead.source)
    ).all()
    total = sum(int(count) for _, count in rows)
    items = [
        SourcePoint(source=source, count=int(count), percent=percent(int(count), total))
        for source, count in sorted(rows, key=lambda row: (-int(row[1]), str(row[0])))
        if int(count) > 0
    ]
    return SourcesResponse(items=items)


def upcoming_follow_ups(
    db: Session, organization_id: UUID, *, limit: int
) -> list[FollowUpRead]:
    moment = utcnow()
    rows = db.scalars(
        select(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            FollowUp.status == FollowUpStatus.PENDING.value,
        )
        .order_by(FollowUp.due_at.asc(), FollowUp.id.asc())
        .limit(limit)
        .options(selectinload(FollowUp.lead), selectinload(FollowUp.assignee))
    ).all()
    return [to_follow_up_read(item, now=moment) for item in rows]


def recent_activity(
    db: Session, organization_id: UUID, *, limit: int
) -> list[ActivityRead]:
    rows = db.scalars(
        select(Activity)
        .where(Activity.organization_id == organization_id)
        .order_by(Activity.created_at.desc(), Activity.id.asc())
        .limit(limit)
        .options(selectinload(Activity.actor_user))
    ).all()
    return [to_activity_read(item) for item in rows]


__all__ = [
    "recent_activity",
    "sources",
    "summary",
    "trends",
    "upcoming_follow_ups",
]
