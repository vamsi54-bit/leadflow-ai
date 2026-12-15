"""Strict, per-kind validation of model output.

Model output is data, never instructions. Anything that is not valid JSON, has
unexpected keys, exceeds a length limit or introduces contact details that are
not in the lead record is rejected with ``502 ai_invalid_response`` rather than
repaired.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.core.errors import AIInvalidResponseError
from app.models.enums import AISuggestionKind

# A hard ceiling on the raw provider text before parsing. It keeps a runaway
# response from reaching the database or the frontend.
MAX_OUTPUT_CHARS = 12_000

_EMAIL_RE = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
)
# Sequences that could be a phone number. A bare 8-digit date is ignored; a
# candidate counts only when it starts with ``+`` or contains at least 10
# digits, which covers the formats the product uses.
_PHONE_RE = re.compile(r"(?<![\d])(\+?\d[\d()\-. ]{6,}\d)(?![\d])")


class _ContentBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SummaryContent(_ContentBase):
    summary: str = Field(min_length=10, max_length=1200)
    key_points: list[str] = Field(min_length=1, max_length=5)
    next_step: str = Field(min_length=5, max_length=300)

    @field_validator("key_points")
    @classmethod
    def clean_points(cls, value: list[str]) -> list[str]:
        return _clean_list(value, min_length=2, max_length=200)


class InsightsContent(_ContentBase):
    headline: str = Field(min_length=5, max_length=200)
    observations: list[str] = Field(min_length=1, max_length=5)
    risks: list[str] = Field(default_factory=list, max_length=3)
    recommended_focus: str = Field(min_length=5, max_length=300)

    @field_validator("observations", "risks")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_list(value, min_length=2, max_length=240)


class NextStepContent(_ContentBase):
    next_step: str = Field(min_length=5, max_length=300)
    rationale: str = Field(min_length=5, max_length=600)
    urgency: Literal["low", "medium", "high"]


class ReplyDraftContent(_ContentBase):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=10, max_length=4000)
    tone: Literal["professional", "friendly", "concise"]


CONTENT_MODELS: dict[AISuggestionKind, type[BaseModel]] = {
    AISuggestionKind.SUMMARY: SummaryContent,
    AISuggestionKind.INSIGHTS: InsightsContent,
    AISuggestionKind.NEXT_STEP: NextStepContent,
    AISuggestionKind.REPLY_DRAFT: ReplyDraftContent,
}


def _clean_list(value: list[str], *, min_length: int, max_length: int) -> list[str]:
    cleaned: list[str] = []
    for item in value:
        text = item.strip()
        if len(text) < min_length or len(text) > max_length:
            raise ValueError("List item length is outside the allowed range.")
        cleaned.append(text)
    return cleaned


def _iter_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _iter_strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _iter_strings(item)]
    return []


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _phone_candidates(text: str) -> list[str]:
    found: list[str] = []
    for match in _PHONE_RE.finditer(text):
        raw = match.group(1)
        digits = _digits(raw)
        if (raw.startswith("+") and len(digits) >= 8) or len(digits) >= 10:
            found.append(digits)
    return found


def _reject_unknown_contacts(content: dict[str, Any], lead: Any) -> None:
    allowed_email = (getattr(lead, "email", None) or "").strip().lower()
    allowed_phone = _digits(getattr(lead, "phone", None) or "")

    for text in _iter_strings(content):
        for email in _EMAIL_RE.findall(text):
            if email.lower() != allowed_email:
                raise AIInvalidResponseError(
                    "The AI provider returned contact details that are not in this lead."
                )
        for phone in _phone_candidates(text):
            if not allowed_phone or (
                phone not in allowed_phone and allowed_phone not in phone
            ):
                raise AIInvalidResponseError(
                    "The AI provider returned contact details that are not in this lead."
                )


def validate_content(
    kind: AISuggestionKind,
    raw_text: str,
    *,
    lead: Any,
) -> dict[str, Any]:
    """Parse and validate one provider response, or raise 502.

    ``lead`` is the ORM lead already scoped to the caller's organization. Only
    its stored email/phone are accepted in generated text.
    """

    if len(raw_text) > MAX_OUTPUT_CHARS:
        raise AIInvalidResponseError(
            "The AI provider returned an overly long response."
        )

    text = raw_text.strip()
    if not text:
        raise AIInvalidResponseError("The AI provider returned an empty response.")

    if text.startswith("```"):
        # We asked for JSON only. Fenced output is not repaired, because doing
        # so would hide a provider/prompt contract violation.
        raise AIInvalidResponseError("The AI provider returned formatted text instead of JSON.")

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIInvalidResponseError(
            "The AI provider returned a response that was not valid JSON."
        ) from exc

    if not isinstance(data, dict):
        raise AIInvalidResponseError(
            "The AI provider returned an unexpected response structure."
        )

    model = CONTENT_MODELS[kind]
    try:
        parsed = model.model_validate(data)
    except ValidationError as exc:
        raise AIInvalidResponseError(
            "The AI provider returned a response that did not match the expected structure."
        ) from exc

    content = parsed.model_dump(mode="json")
    _reject_unknown_contacts(content, lead)
    return content


__all__ = [
    "CONTENT_MODELS",
    "InsightsContent",
    "MAX_OUTPUT_CHARS",
    "NextStepContent",
    "ReplyDraftContent",
    "SummaryContent",
    "validate_content",
]
