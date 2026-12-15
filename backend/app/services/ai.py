"""Review-first AI suggestions.

Phase 8 connects a provider behind a strict pipeline:

    guard -> load only this lead's stored fields -> prompt -> provider ->
    strict per-kind validation -> persist a *suggestion*

Generation never writes to a lead and never sends anything. A person decides
whether to apply a suggestion, and that action is recorded as activity. When no
provider is configured the service answers honestly with ``503 ai_unavailable``
and invents nothing.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.ai import (
    PROMPT_VERSION,
    GeminiProvider,
    ProviderOutput,
    build_prompt,
    validate_content,
)
from app.ai.prompts import MAX_PROMPT_CHARS
from app.core.config import Settings
from app.core.errors import (
    AIInvalidResponseError,
    AIUnavailableError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.ai import AISuggestion
from app.models.enums import (
    ActivityType,
    ActorType,
    AISuggestionKind,
    AISuggestionStatus,
    LeadPriority,
)
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.note import LeadNote
from app.models.user import User
from app.schemas.ai import AIStatusRead, AISuggestionRead
from app.schemas.common import Page
from app.schemas.lead import LeadRead
from app.services.leads import read_lead

DISABLED_REASON = (
    "AI generation is disabled in this build. Set AI_ENABLED=true and configure "
    "a provider to enable it."
)
NO_PROVIDER_REASON = (
    "AI is enabled but no supported provider is configured. Set AI_PROVIDER=gemini."
)
MISSING_KEY_REASON = (
    "AI is enabled but GEMINI_API_KEY is not configured. Generation is unavailable."
)
ENABLED_REASON = (
    "AI generation is enabled. Every suggestion still needs a human to review it; "
    "nothing is sent or changed automatically."
)

FEATURES = [
    AISuggestionKind.SUMMARY,
    AISuggestionKind.INSIGHTS,
    AISuggestionKind.REPLY_DRAFT,
    AISuggestionKind.NEXT_STEP,
]

# A repeated request for unchanged lead data reuses the stored suggestion for a
# day. This protects the free quota and avoids duplicate provider calls.
CACHE_TTL_HOURS = 24
_MAX_MESSAGE_CHARS = 1500
_MAX_NOTE_CHARS = 400
_MAX_NOTES = 6
_MAX_ACTIVITIES = 8
_MAX_FOLLOW_UPS = 5


def _availability(settings: Settings) -> tuple[str | None, str]:
    """Return ``(provider_name, reason)`` without ever inventing availability."""

    if not settings.ai_enabled:
        return None, DISABLED_REASON
    provider_name = (settings.ai_provider or "").strip().lower()
    if provider_name != "gemini":
        return None, NO_PROVIDER_REASON
    if not (settings.gemini_api_key or "").strip():
        return None, MISSING_KEY_REASON
    return provider_name, ENABLED_REASON


def build_provider(settings: Settings) -> GeminiProvider | None:
    provider_name, _ = _availability(settings)
    if provider_name is None:
        return None
    return GeminiProvider(
        api_key=(settings.gemini_api_key or "").strip(),
        model=settings.gemini_model,
    )


def status(settings: Settings) -> AIStatusRead:
    provider_name, reason = _availability(settings)
    enabled = provider_name is not None
    return AIStatusRead(
        enabled=enabled,
        provider=provider_name if enabled else None,
        model=settings.gemini_model if enabled else None,
        reason=reason,
        features=FEATURES,
    )


def to_suggestion_read(
    suggestion: AISuggestion, *, cached: bool = False
) -> AISuggestionRead:
    return AISuggestionRead(
        id=suggestion.id,
        lead_id=suggestion.lead_id,
        lead_name=suggestion.lead.name if suggestion.lead is not None else None,
        kind=AISuggestionKind(suggestion.kind),
        status=AISuggestionStatus(suggestion.status),
        provider=suggestion.provider,
        model=suggestion.model,
        content=suggestion.content or {},
        latency_ms=suggestion.latency_ms,
        cached=cached,
        created_at=suggestion.created_at,
    )


def list_suggestions(
    db: Session,
    organization_id: UUID,
    *,
    lead_id: UUID | None,
    kind: AISuggestionKind | None,
    page: int,
    page_size: int,
) -> Page[AISuggestionRead]:
    filters = [Lead.organization_id == organization_id]
    if lead_id is not None:
        filters.append(AISuggestion.lead_id == lead_id)
    if kind is not None:
        filters.append(AISuggestion.kind == kind.value)

    total = int(
        db.scalar(
            select(func.count())
            .select_from(AISuggestion)
            .join(Lead, AISuggestion.lead_id == Lead.id)
            .where(*filters)
        )
        or 0
    )
    rows = db.scalars(
        select(AISuggestion)
        .join(Lead, AISuggestion.lead_id == Lead.id)
        .where(*filters)
        .order_by(AISuggestion.created_at.desc(), AISuggestion.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(selectinload(AISuggestion.lead))
    ).all()
    total_pages = (total + page_size - 1) // page_size if total else 0
    return Page[AISuggestionRead](
        items=[to_suggestion_read(item) for item in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat().replace("+00:00", "Z")


def _trim(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    text = value.strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}…"


def _lead_record(db: Session, lead: Lead) -> dict[str, Any]:
    """Build the only data the model may see: stored fields for this lead."""

    notes = db.scalars(
        select(LeadNote)
        .where(LeadNote.lead_id == lead.id)
        .order_by(LeadNote.created_at.desc(), LeadNote.id.asc())
        .limit(_MAX_NOTES)
        .options(selectinload(LeadNote.author))
    ).all()
    activities = db.scalars(
        select(Activity)
        .where(Activity.lead_id == lead.id, Activity.organization_id == lead.organization_id)
        .order_by(Activity.created_at.desc(), Activity.id.asc())
        .limit(_MAX_ACTIVITIES)
    ).all()
    follow_ups = db.scalars(
        select(FollowUp)
        .where(FollowUp.lead_id == lead.id, FollowUp.status == "pending")
        .order_by(FollowUp.due_at.asc())
        .limit(_MAX_FOLLOW_UPS)
    ).all()

    record: dict[str, Any] = {
        "name": lead.name,
        "email": lead.email,
        "phone": lead.phone,
        "course_interest": lead.course_interest,
        "preferred_contact_method": lead.preferred_contact_method,
        "message": _trim(lead.message, _MAX_MESSAGE_CHARS),
        "source": lead.source,
        "status": lead.status,
        "priority": lead.priority,
        "owner_name": lead.owner.name if lead.owner is not None else None,
        "enquiry_count": lead.enquiry_count,
        "created_at": _iso(lead.created_at),
        "last_activity_at": _iso(lead.last_activity_at),
        "last_contacted_at": _iso(lead.last_contacted_at),
        "notes": [
            {
                "body": _trim(note.body, _MAX_NOTE_CHARS),
                "author": note.author.name if note.author is not None else None,
                "created_at": _iso(note.created_at),
            }
            for note in notes
        ],
        "recent_activity": [
            {
                "type": activity.type,
                "summary": _trim(activity.summary, 200),
                "created_at": _iso(activity.created_at),
            }
            for activity in activities
        ],
        "pending_follow_ups": [
            {"due_at": _iso(item.due_at), "notes": _trim(item.notes, 200)}
            for item in follow_ups
        ],
    }

    # Keep the prompt bounded without ever inventing content: drop the oldest
    # optional context first, then shorten the free-text message.
    serialised = json.dumps(record, ensure_ascii=False, default=str)
    if len(serialised) > MAX_PROMPT_CHARS:
        record["recent_activity"] = []
        record["pending_follow_ups"] = []
        while (
            len(json.dumps(record, ensure_ascii=False, default=str)) > MAX_PROMPT_CHARS
            and record["notes"]
        ):
            record["notes"].pop()
        while (
            len(json.dumps(record, ensure_ascii=False, default=str)) > MAX_PROMPT_CHARS
            and record.get("message")
        ):
            record["message"] = _trim(str(record["message"]), len(str(record["message"])) // 2)
    return record


def _input_hash(
    kind: AISuggestionKind,
    record: dict[str, Any],
    *,
    tone: str,
    provider_name: str,
    model: str,
) -> str:
    canonical = json.dumps(
        {
            "version": PROMPT_VERSION,
            "kind": kind.value,
            "tone": tone,
            "provider": provider_name,
            "model": model,
            "record": record,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _find_cached(
    db: Session,
    lead: Lead,
    *,
    kind: AISuggestionKind,
    input_hash: str,
) -> AISuggestion | None:
    cutoff = utcnow() - timedelta(hours=CACHE_TTL_HOURS)
    return db.scalar(
        select(AISuggestion)
        .where(
            AISuggestion.lead_id == lead.id,
            AISuggestion.organization_id == lead.organization_id,
            AISuggestion.kind == kind.value,
            AISuggestion.status == AISuggestionStatus.READY.value,
            AISuggestion.input_hash == input_hash,
            AISuggestion.created_at >= cutoff,
        )
        .order_by(AISuggestion.created_at.desc())
        .limit(1)
        .options(selectinload(AISuggestion.lead))
    )


def _record_failure(
    db: Session,
    *,
    lead: Lead,
    kind: AISuggestionKind,
    actor: User,
    input_hash: str,
    provider_name: str,
    model: str | None,
    output: ProviderOutput | None,
    error_code: str,
) -> None:
    """Persist a ``failed`` row for an unusable provider response.

    Only invalid/empty/overlong/schema-breaking output lands here. Transport,
    quota and credential failures raise before this point so they do not spam
    the suggestion list.
    """

    suggestion = AISuggestion(
        organization_id=lead.organization_id,
        lead_id=lead.id,
        kind=kind.value,
        status=AISuggestionStatus.FAILED.value,
        provider=provider_name,
        model=model,
        input_hash=input_hash,
        content={},
        latency_ms=output.latency_ms if output is not None else None,
        error_code=error_code[:60],
        created_by=actor.id,
    )
    db.add(suggestion)
    try:
        db.commit()
    except Exception:  # pragma: no cover - defensive; never mask the AI error
        db.rollback()


def generate(
    db: Session,
    *,
    settings: Settings,
    organization_id: UUID,
    lead: Lead,
    kind: AISuggestionKind,
    actor: User,
    tone: str = "professional",
    provider: Any | None = None,
) -> AISuggestionRead:
    """Generate one suggestion for one lead, or raise a mapped domain error."""

    if lead.organization_id != organization_id:
        # Defence in depth: a service caller must never cross a workspace.
        raise NotFoundError("Lead not found.")
    if kind not in FEATURES:
        raise BadRequestError("This suggestion kind is not generated in this build.")

    resolved = provider or build_provider(settings)
    if resolved is None:
        _, reason = _availability(settings)
        raise AIUnavailableError(reason)

    record = _lead_record(db, lead)
    input_hash = _input_hash(
        kind,
        record,
        tone=tone,
        provider_name=resolved.name,
        model=resolved.model,
    )
    cached = _find_cached(db, lead, kind=kind, input_hash=input_hash)
    if cached is not None:
        return to_suggestion_read(cached, cached=True)

    system_instruction, prompt = build_prompt(kind, record, tone=tone)

    output: ProviderOutput | None = None
    try:
        output = resolved.generate(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=settings.ai_max_output_tokens,
            timeout_seconds=settings.ai_request_timeout_seconds,
        )
        content = validate_content(kind, output.text, lead=lead)
    except AIInvalidResponseError as exc:
        _record_failure(
            db,
            lead=lead,
            kind=kind,
            actor=actor,
            input_hash=input_hash,
            provider_name=resolved.name,
            model=output.model if output is not None else resolved.model,
            output=output,
            error_code=exc.code,
        )
        raise

    suggestion = AISuggestion(
        organization_id=lead.organization_id,
        lead_id=lead.id,
        kind=kind.value,
        status=AISuggestionStatus.READY.value,
        provider=resolved.name,
        model=output.model or resolved.model,
        input_hash=input_hash,
        content=content,
        latency_ms=output.latency_ms,
        created_by=actor.id,
    )
    db.add(suggestion)
    db.commit()
    db.refresh(suggestion)
    return to_suggestion_read(suggestion)


def _load(
    db: Session, organization_id: UUID, suggestion_id: UUID
) -> AISuggestion:
    suggestion = db.scalar(
        select(AISuggestion)
        .join(Lead, AISuggestion.lead_id == Lead.id)
        .where(
            AISuggestion.id == suggestion_id,
            Lead.organization_id == organization_id,
        )
        .options(selectinload(AISuggestion.lead))
    )
    if suggestion is None:
        raise NotFoundError("Suggestion not found.")
    return suggestion


def _content_value(content: dict[str, Any], key: str) -> str | None:
    value = content.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else None


def apply_suggestion(
    db: Session,
    *,
    organization_id: UUID,
    suggestion_id: UUID,
    actor: User,
) -> tuple[AISuggestionRead, LeadRead | None]:
    suggestion = _load(db, organization_id, suggestion_id)
    if suggestion.status != AISuggestionStatus.READY.value:
        raise ConflictError("This suggestion has already been decided.")
    kind = AISuggestionKind(suggestion.kind)
    if kind in FEATURES:
        # The four Phase 8 capabilities are reference material: a person reads
        # or copies them. Only the legacy stored-only kinds write to a lead.
        raise ConflictError(
            "This suggestion is reference only and cannot be applied to a lead.",
            code="automation_not_applicable",
        )

    lead = suggestion.lead
    content = suggestion.content or {}
    changed: dict[str, str] = {}
    now = utcnow()

    if kind is AISuggestionKind.CATEGORIZATION:
        course = _content_value(content, "course_interest") or _content_value(
            content, "course_category"
        )
        if course:
            lead.course_interest = course
            changed["course_interest"] = course
        priority = _content_value(content, "priority")
        if priority in {item.value for item in LeadPriority}:
            lead.priority = priority
            changed["priority"] = priority
    elif kind is AISuggestionKind.PRIORITY:
        priority = _content_value(content, "priority")
        if priority in {item.value for item in LeadPriority}:
            lead.priority = priority
            changed["priority"] = priority

    suggestion.status = AISuggestionStatus.APPLIED.value
    suggestion.applied_at = now
    if changed:
        lead.last_activity_at = now

    db.add(
        Activity(
            organization_id=organization_id,
            lead_id=lead.id,
            actor_type=ActorType.USER.value,
            actor_user_id=actor.id,
            actor_label=actor.name,
            type=ActivityType.AI_SUGGESTION_APPLIED.value,
            summary=f"AI {kind.value.replace('_', ' ')} suggestion applied.",
            metadata_={"suggestion_id": str(suggestion.id), "changed": changed},
        )
    )
    db.commit()
    db.refresh(suggestion)
    db.refresh(lead)
    return to_suggestion_read(suggestion), read_lead(db, lead)


def dismiss_suggestion(
    db: Session, *, organization_id: UUID, suggestion_id: UUID
) -> None:
    suggestion = _load(db, organization_id, suggestion_id)
    if suggestion.status == AISuggestionStatus.DISMISSED.value:
        return
    if suggestion.status != AISuggestionStatus.READY.value:
        raise ConflictError("This suggestion has already been decided.")
    suggestion.status = AISuggestionStatus.DISMISSED.value
    db.commit()


__all__ = [
    "CACHE_TTL_HOURS",
    "FEATURES",
    "apply_suggestion",
    "build_provider",
    "dismiss_suggestion",
    "generate",
    "list_suggestions",
    "status",
    "to_suggestion_read",
]
