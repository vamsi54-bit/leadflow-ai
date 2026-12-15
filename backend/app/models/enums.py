"""Canonical enum values shared by ORM models and Pydantic schemas."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    OWNER = "owner"


class LeadStatus(StrEnum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    LOST = "lost"
    ARCHIVED = "archived"


class LeadPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class LeadSource(StrEnum):
    WEBSITE_FORM = "website_form"
    REFERRAL = "referral"
    WALK_IN = "walk_in"
    PHONE = "phone"
    WHATSAPP = "whatsapp"
    SOCIAL = "social"
    EVENT = "event"
    OTHER = "other"


class ContactMethod(StrEnum):
    EMAIL = "email"
    PHONE = "phone"
    WHATSAPP = "whatsapp"
    SMS = "sms"


class FollowUpStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ActorType(StrEnum):
    USER = "user"
    SYSTEM = "system"
    AUTOMATION = "automation"
    AI = "ai"


class ActivityType(StrEnum):
    LEAD_CREATED = "lead_created"
    LEAD_UPDATED = "lead_updated"
    STATUS_CHANGED = "status_changed"
    PRIORITY_CHANGED = "priority_changed"
    OWNER_CHANGED = "owner_changed"
    NOTE_ADDED = "note_added"
    NOTE_UPDATED = "note_updated"
    NOTE_DELETED = "note_deleted"
    FOLLOW_UP_SCHEDULED = "follow_up_scheduled"
    FOLLOW_UP_RESCHEDULED = "follow_up_rescheduled"
    FOLLOW_UP_COMPLETED = "follow_up_completed"
    FOLLOW_UP_CANCELLED = "follow_up_cancelled"
    AUTOMATION_RUN = "automation_run"
    NOTIFICATION_SENT = "notification_sent"
    NOTIFICATION_FAILED = "notification_failed"
    AI_SUGGESTION_GENERATED = "ai_suggestion_generated"
    AI_SUGGESTION_APPLIED = "ai_suggestion_applied"
    LEAD_ARCHIVED = "lead_archived"
    LEAD_RESTORED = "lead_restored"
    DUPLICATE_ENQUIRY = "duplicate_enquiry"


class AutomationKey(StrEnum):
    NEW_LEAD_ACKNOWLEDGEMENT = "new_lead_acknowledgement"
    OWNER_NEW_LEAD_ALERT = "owner_new_lead_alert"
    FOLLOW_UP_REMINDER = "follow_up_reminder"
    INACTIVE_LEAD_DETECTION = "inactive_lead_detection"
    STATUS_CHANGE_NOTIFICATION = "status_change_notification"


class AutomationTrigger(StrEnum):
    LEAD_CREATED = "lead_created"
    LEAD_STATUS_CHANGED = "lead_status_changed"
    FOLLOW_UP_DUE = "follow_up_due"
    LEAD_INACTIVE = "lead_inactive"


class AutomationAction(StrEnum):
    SEND_EMAIL = "send_email"
    CREATE_FOLLOW_UP = "create_follow_up"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class NotificationStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    SUPPRESSED = "suppressed"
    LOGGED = "logged"


class AISuggestionKind(StrEnum):
    # Phase 8 generation capabilities.
    SUMMARY = "summary"
    INSIGHTS = "insights"
    REPLY_DRAFT = "reply_draft"
    NEXT_STEP = "next_step"
    # Legacy kinds kept readable and applicable so stored suggestions are never
    # discarded. They are not offered for generation in this build.
    CATEGORIZATION = "categorization"
    PRIORITY = "priority"


class AISuggestionStatus(StrEnum):
    READY = "ready"
    APPLIED = "applied"
    DISMISSED = "dismissed"
    FAILED = "failed"


# The key fixes the trigger and action for each automation. Keeping the mapping
# beside the enum means Phase 5 provisioning and Phase 6 execution agree.
AUTOMATION_CONTRACT: dict[AutomationKey, tuple[AutomationTrigger, AutomationAction]] = {
    AutomationKey.NEW_LEAD_ACKNOWLEDGEMENT: (
        AutomationTrigger.LEAD_CREATED,
        AutomationAction.SEND_EMAIL,
    ),
    AutomationKey.OWNER_NEW_LEAD_ALERT: (
        AutomationTrigger.LEAD_CREATED,
        AutomationAction.SEND_EMAIL,
    ),
    AutomationKey.FOLLOW_UP_REMINDER: (
        AutomationTrigger.FOLLOW_UP_DUE,
        AutomationAction.SEND_EMAIL,
    ),
    AutomationKey.INACTIVE_LEAD_DETECTION: (
        AutomationTrigger.LEAD_INACTIVE,
        AutomationAction.CREATE_FOLLOW_UP,
    ),
    AutomationKey.STATUS_CHANGE_NOTIFICATION: (
        AutomationTrigger.LEAD_STATUS_CHANGED,
        AutomationAction.SEND_EMAIL,
    ),
}
