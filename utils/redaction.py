"""Redact credentials and credential-bearing URL parameters from logs."""

from __future__ import annotations

import os
import re
from typing import Any


SECRET_ENV_NAMES = (
    "ODDS_API_KEY",
    "CRICKET_DATA_API_KEY",
    "OPENCODE_API_KEY",
    "OPENAI_API_KEY",
)


def redact_sensitive(value: Any) -> str:
    text = str(value)
    for name in SECRET_ENV_NAMES:
        secret = os.getenv(name, "")
        if secret:
            text = text.replace(secret, "[REDACTED]")
    text = re.sub(
        r"(?i)([?&](?:api[_-]?key|apikey|token|access_token|key)=)[^&\s'\"]+",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(r"(?i)(authorization:\s*bearer\s+)[^\s,;]+", r"\1[REDACTED]", text)
    return text
