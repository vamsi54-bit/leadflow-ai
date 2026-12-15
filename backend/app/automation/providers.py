"""Email delivery abstraction.

This build deliberately ships no real sender. The only provider is
``RecordedOnlyProvider``: a notification row is written with
``status='logged'`` and ``provider='recorded_only'``, and the API/UI must say the
message was recorded, not sent. A future provider implements the same protocol
without changing the engine.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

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


class BrevoEmailProvider:
    name = "brevo"

    def __init__(self, settings: Settings):
        self.api_key = settings.brevo_api_key
        self.sender = settings.email_from
        self.timeout = settings.brevo_timeout_seconds

    def send(
        self, recipient: str, subject: str, body: str
    ) -> DeliveryResult:

        payload = {
            "sender": {
                "name": "LeadFlow AI",
                "email": self.sender,
            },
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": body,
        }

        request = Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "api-key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read())

            return DeliveryResult(
                status=NotificationStatus.SENT,
                provider=self.name,
                provider_message_id=result.get("messageId"),
            )

        except HTTPError as exc:
            raise ProviderError(
                code=f"brevo_http_{exc.code}",
                message=f"Brevo returned HTTP {exc.code}",
                transient=exc.code == 429,
            ) from exc

        except (URLError, TimeoutError) as exc:
            raise ProviderError(
                code="brevo_connection_error",
                message="Email provider connection failed.",
                transient=False,
            ) from exc


def get_email_provider(settings: Settings) -> EmailProvider:
    if settings.email_provider == "brevo":
        if settings.brevo_api_key and settings.email_from:
            return BrevoEmailProvider(settings)

        logger.warning(
            "Brevo configuration incomplete. Using recorded-only mode."
        )

    return RecordedOnlyProvider()


__all__ = [
    "DeliveryResult",
    "EmailProvider",
    "ProviderError",
    "RECORDED_ONLY_PROVIDER",
    "RecordedOnlyProvider",
    "BrevoEmailProvider",
    "get_email_provider",
]