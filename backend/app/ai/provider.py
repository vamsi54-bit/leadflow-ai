"""The provider contract every AI adapter implements.

A provider returns raw text. It never validates, persists or applies anything:
that happens once, in the shared pipeline, so swapping providers cannot weaken
the schema or the human-review rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ProviderOutput:
    """One completed provider call."""

    text: str
    model: str
    latency_ms: int


@runtime_checkable
class AIProvider(Protocol):
    """Minimal surface the AI service depends on."""

    name: str
    model: str

    def generate(
        self,
        *,
        system_instruction: str,
        prompt: str,
        max_output_tokens: int,
        timeout_seconds: float,
    ) -> ProviderOutput:
        """Return the model's raw text or raise a mapped AI domain error."""
        ...


__all__ = ["AIProvider", "ProviderOutput"]
