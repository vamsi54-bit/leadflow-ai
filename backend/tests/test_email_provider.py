import pytest
from urllib.error import HTTPError
from app.automation.providers import ProviderError

from unittest.mock import patch, MagicMock

from app.core.config import Settings
from app.automation.providers import get_email_provider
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
        (429, True),
        (500, False),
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