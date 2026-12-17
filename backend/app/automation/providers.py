"""Email delivery abstraction.

``RecordedOnlyProvider`` is used when no provider is configured: a notification
row is written with ``status='logged'`` and ``provider='recorded_only'``, and the
API/UI says the message was recorded rather than sent. ``BrevoEmailProvider``
performs the real HTTPS delivery when configured.

Ambiguous transport failures (timeouts, connection resets, unreadable 2xx
responses) are deliberately *not* retried automatically. The request may have
reached the provider, so a retry could send the same message twice; operators
reconcile those rows from the delivery log instead.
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
                raw_body = response.read()

            # A 2xx response means Brevo accepted the message. If the body is
            # not the documented JSON we still record success: retrying could
            # deliver a second copy. Only the message id is lost.
            message_id: str | None = None
            try:
                parsed = json.loads(raw_body)
            except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError):
                logger.warning(
                    "Brevo returned a 2xx response with an unreadable body; "
                    "recording the message as sent without a provider id."
                )
            else:
                if isinstance(parsed, dict):
                    value = parsed.get("messageId")
                    if isinstance(value, str) and value:
                        message_id = value

            return DeliveryResult(
                status=NotificationStatus.SENT,
                provider=self.name,
                provider_message_id=message_id,
            )

        except HTTPError as exc:
            # 429 and 5xx are definite rejections: retry with backoff. Other
            # 4xx responses are permanent and must not be retried.
            transient = exc.code == 429 or 500 <= exc.code < 600 or exc.code in {
                408,
                425,
            }
            raise ProviderError(
                code=f"brevo_http_{exc.code}",
                message=f"Brevo returned HTTP {exc.code}",
                transient=transient,
            ) from exc

        except (URLError, TimeoutError, OSError) as exc:
            # The request may have reached Brevo before the connection failed.
            # Retrying is unsafe because it can duplicate a delivered email.
            raise ProviderError(
                code="brevo_delivery_unknown",
                message=(
                    "The email provider connection failed; delivery status is "
                    "unknown and the message was not retried automatically."
                ),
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