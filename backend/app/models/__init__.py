"""Import every model so SQLAlchemy and Alembic see the complete metadata."""

from app.models.activity import Activity
from app.models.ai import AISuggestion
from app.models.auth import PasswordResetToken, UserSession
from app.models.automation import Automation, AutomationRun
from app.models.email_suppression import EmailSuppression
from app.models.follow_up import FollowUp
from app.models.idempotency import IdempotencyKey
from app.models.lead import Lead
from app.models.note import LeadNote
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.rate_limit import RateLimitEvent
from app.models.user import User

__all__ = [
    "Activity",
    "AISuggestion",
    "Automation",
    "AutomationRun",
    "EmailSuppression",
    "FollowUp",
    "IdempotencyKey",
    "Lead",
    "LeadNote",
    "Notification",
    "Organization",
    "PasswordResetToken",
    "RateLimitEvent",
    "User",
    "UserSession",
]
