"""Google Gemini REST adapter.

No SDK dependency and no key in the URL: the API key travels in the
``x-goog-api-key`` header, is never logged and never reaches the browser. The
transport is injectable so tests never touch the network.
"""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol
from urllib import error as urlerror
from urllib import parse, request

from app.ai.provider import ProviderOutput
from app.core.errors import (
    AIInvalidResponseError,
    AIProviderError,
    AIQuotaExceededError,
    AITimeoutError,
    AIUnavailableError,
)

GEMINI_API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"

_SAFETY_FINISH_REASONS = {
    "SAFETY",
    "RECITATION",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
}


@dataclass(frozen=True)
class TransportResponse:
    status: int
    headers: Mapping[str, str]
    body: bytes


class Transport(Protocol):
    def __call__(
        self,
        *,
        url: str,
        headers: dict[str, str],
        body: bytes,
        timeout: float,
    ) -> TransportResponse: ...


def urllib_transport(
    *, url: str, headers: dict[str, str], body: bytes, timeout: float
) -> TransportResponse:
    """POST over HTTPS using the standard library (blocking, bounded)."""

    req = request.Request(url, data=body, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=timeout) as response:  # noqa: S310 - fixed https host
            return TransportResponse(
                status=response.status,
                headers=dict(response.headers.items()),
                body=response.read(),
            )
    except urlerror.HTTPError as exc:
        return TransportResponse(
            status=exc.code,
            headers=dict(exc.headers.items()) if exc.headers else {},
            body=exc.read(),
        )
    except urlerror.URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise AITimeoutError() from exc
        raise AIProviderError() from exc
    except TimeoutError as exc:
        raise AITimeoutError() from exc
    except OSError as exc:
        raise AIProviderError() from exc


def _retry_after(headers: Mapping[str, str]) -> int | None:
    for name, value in headers.items():
        if name.lower() != "retry-after":
            continue
        try:
            return max(1, int(float(value)))
        except (TypeError, ValueError):
            return None
    return None


class GeminiProvider:
    """A thin, stateless adapter around ``generateContent``."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        transport: Transport | None = None,
        api_root: str = GEMINI_API_ROOT,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._transport = transport or urllib_transport
        self._api_root = api_root.rstrip("/")

    def generate(
        self,
        *,
        system_instruction: str,
        prompt: str,
        max_output_tokens: int,
        timeout_seconds: float,
    ) -> ProviderOutput:
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": max_output_tokens,
                "responseMimeType": "application/json",
            },
        }
        url = (
            f"{self._api_root}/{parse.quote(self.model, safe='')}:generateContent"
        )
        started = time.monotonic()
        response = self._transport(
            url=url,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "x-goog-api-key": self._api_key,
            },
            body=json.dumps(payload).encode("utf-8"),
            timeout=timeout_seconds,
        )
        latency_ms = max(0, int((time.monotonic() - started) * 1000))
        self._raise_for_status(response)

        try:
            data = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AIInvalidResponseError(
                "The AI provider returned a response that was not valid JSON."
            ) from exc

        text = self._extract_text(data)
        return ProviderOutput(text=text, model=self.model, latency_ms=latency_ms)

    def _raise_for_status(self, response: TransportResponse) -> None:
        status = response.status
        if status < 400:
            return
        if status == 429:
            raise AIQuotaExceededError(retry_after=_retry_after(response.headers))
        if status in {401, 403}:
            raise AIUnavailableError(
                "The AI provider rejected the configured credentials."
            )
        if status == 404:
            raise AIUnavailableError("The configured AI model is not available.")
        if status == 400:
            detail = response.body.decode("utf-8", errors="ignore").lower()
            if "api key" in detail or "api_key" in detail:
                raise AIUnavailableError(
                    "The AI provider rejected the configured credentials."
                )
            raise AIProviderError("The AI provider rejected the request.")
        raise AIProviderError()

    def _extract_text(self, data: Any) -> str:
        if not isinstance(data, dict):
            raise AIInvalidResponseError(
                "The AI provider returned an unexpected response structure."
            )

        feedback = data.get("promptFeedback")
        if isinstance(feedback, dict) and feedback.get("blockReason"):
            raise AIInvalidResponseError(
                "The AI provider declined to produce content for this lead."
            )

        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise AIInvalidResponseError("The AI provider returned an empty response.")

        candidate = candidates[0]
        if not isinstance(candidate, dict):
            raise AIInvalidResponseError(
                "The AI provider returned an unexpected response structure."
            )
        if candidate.get("finishReason") in _SAFETY_FINISH_REASONS:
            raise AIInvalidResponseError(
                "The AI provider declined to produce content for this lead."
            )

        content = candidate.get("content")
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list):
            raise AIInvalidResponseError("The AI provider returned an empty response.")

        chunks: list[str] = []
        for part in parts:
            if not isinstance(part, dict) or part.get("thought"):
                continue
            value = part.get("text")
            if isinstance(value, str):
                chunks.append(value)

        text = "".join(chunks).strip()
        if not text:
            raise AIInvalidResponseError("The AI provider returned an empty response.")
        return text


__all__ = [
    "GEMINI_API_ROOT",
    "GeminiProvider",
    "Transport",
    "TransportResponse",
    "urllib_transport",
]
