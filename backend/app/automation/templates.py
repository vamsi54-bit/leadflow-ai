"""Allow-listed template rendering for automation messages.

The database stores templates, never rendered secrets. Only the fixed variable
set in ``services.automations`` can be interpolated, and values are HTML-escaped
for message bodies so a lead-supplied name cannot inject markup.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.services.automations import TEMPLATE_RE


def render_template(
    template: str,
    values: Mapping[str, Any],
    *,
    html_escape: bool = False,
) -> str:
    """Replace ``{{variable}}`` tokens from stored values only."""

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        value = values.get(name, "")
        text = "" if value is None else str(value)
        if html_escape:
            return html.escape(text)
        # Subject lines must stay single-line; bodies keep embedded whitespace
        # when they are not HTML-escaped.
        return text.replace("\r", " ").replace("\n", " ")

    return TEMPLATE_RE.sub(replace, template)


def format_due_at(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.strftime("%Y-%m-%d %H:%M UTC")


__all__ = ["format_due_at", "render_template"]
