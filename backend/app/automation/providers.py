"""Email delivery abstraction.

This build deliberately ships no real sender. The only provider is
``RecordedOnlyProvider``: a notification row is written with
``status='logged'`` and ``provider='recorded_only'``, and the API/UI must say the
message was recorded, not sent. A future provider implements the same protocol
without changing the engine.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings
from app.models.enums import NotificationStatus

logger = logging.getLogger(__name__)

RECORDED_ONLY_PROVIDER = "recorded_only"


@dataclass(frozen=True)
class DeliveryResult:
    status: NotificationStatus
    provider: str
    provider_message_id: str | None = None
    error_message: str | None = None
    transient: bool = False


class ProviderError(Exception):
    """A provider call failed. ``transient`` controls retry eligibility."""

    def __init__(
        self, code: str, message: str, *, transient: bool = True
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.transient = transient


class EmailProvider(Protocol):
    name: str

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        ...


class RecordedOnlyProvider:
    """Records intent without transmitting anything."""

    name = RECORDED_ONLY_PROVIDER

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        return DeliveryResult(
            status=NotificationStatus.LOGGED,
            provider=RECORDED_ONLY_PROVIDER,
            error_message=None,
        )


def get_email_provider(settings: Settings) -> EmailProvider:
    """Return the configured provider.

    No paid service and no real sender is implemented in Phase 6. If an
    operator sets ``EMAIL_PROVIDER``, the engine still records honestly rather
    than pretending a message left the process.
    """

    if settings.email_provider:
        logger.info(
            "EMAIL_PROVIDER=%s is configured, but this build only records "
            "notifications; no email was transmitted.",
            settings.email_provider,
        )
    return RecordedOnlyProvider()


__all__ = [
    "DeliveryResult",
    "EmailProvider",
    "ProviderError",
    "RECORDED_ONLY_PROVIDER",
    "RecordedOnlyProvider",
    "get_email_provider",
]
