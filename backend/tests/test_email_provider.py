from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import pytest

from app.automation.providers import ProviderError, get_email_provider
from app.core.config import Settings
from app.models.enums import NotificationStatus


def test_recorded_only():
    settings = Settings(email_provider=None)
    provider = get_email_provider(settings)

    assert provider.name == "recorded_only"


def test_brevo_missing_key():
    settings = Settings(
        email_provider="brevo",
        brevo_api_key=None,
    )

    assert get_email_provider(settings).name == "recorded_only"


def test_brevo_send():
    settings = Settings(
        email_provider="brevo",
        brevo_api_key="fake-test-key",
        email_from="sender@example.com",
    )

    provider = get_email_provider(settings)
    assert provider.name == "brevo"

    with patch("app.automation.providers.urlopen") as mock:
        response = MagicMock()
        response.read.return_value = b'{"messageId":"test-123"}'
        mock.return_value.__enter__.return_value = response

        result = provider.send(
            "recipient@example.com",
            "Test email",
            "Hello from LeadFlow AI",
        )

    assert result.status == NotificationStatus.SENT
    assert result.provider == "brevo"
    assert result.provider_message_id == "test-123"

@pytest.mark.parametrize(
    "status_code, transient",
    [
        (401, False),
        (403, False),
        (408, True),
        (429, True),
        (500, True),
        (503, True),
    ],
)
def test_brevo_http_error(status_code, transient):
    settings = Settings(
        email_provider="brevo",
        brevo_api_key="fake-test-key",
        email_from="sender@example.com",
    )

    provider = get_email_provider(settings)

    with patch("app.automation.providers.urlopen") as mock:
        mock.side_effect = HTTPError(
            url="https://api.brevo.com/v3/smtp/email",
            code=status_code,
            msg="Test error",
            hdrs=None,
            fp=None,
        )

        with pytest.raises(ProviderError) as exc:
            provider.send(
                "recipient@example.com",
                "Test",
                "Test message",
            )

    assert exc.value.transient == transient
    assert exc.value.code == f"brevo_http_{status_code}"


def test_brevo_transport_failure_is_ambiguous_and_not_retried():
    settings = Settings(
        email_provider="brevo",
        brevo_api_key="fake-test-key",
        email_from="sender@example.com",
    )
    provider = get_email_provider(settings)

    with patch("app.automation.providers.urlopen") as mock:
        mock.side_effect = TimeoutError("timed out")

        with pytest.raises(ProviderError) as exc:
            provider.send("recipient@example.com", "Test", "Body")

    assert exc.value.code == "brevo_delivery_unknown"
    # A retry could deliver a second copy, so the failure is terminal.
    assert exc.value.transient is False


def test_brevo_unreadable_success_body_is_treated_as_sent():
    settings = Settings(
        email_provider="brevo",
        brevo_api_key="fake-test-key",
        email_from="sender@example.com",
    )
    provider = get_email_provider(settings)

    with patch("app.automation.providers.urlopen") as mock:
        response = MagicMock()
        response.read.return_value = b"<html>accepted</html>"
        mock.return_value.__enter__.return_value = response

        result = provider.send("recipient@example.com", "Test", "Body")

    assert result.status == NotificationStatus.SENT
    assert result.provider_message_id is None