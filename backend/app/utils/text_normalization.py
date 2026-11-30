from __future__ import annotations

import html
import re
import unicodedata
from typing import Any

from ftfy import fix_text

_WS_RE = re.compile(r"\s+")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def normalize_text(value: Any, *, keep_newlines: bool = False) -> str | None:
    """Normalize display text without mutating raw snapshots.

    - Repairs common Unicode/mojibake issues with ftfy
    - Unescapes HTML entities
    - Normalizes Unicode to NFC
    - Removes zero-width chars
    - Collapses whitespace
    """
    if value is None:
        return None
    text = str(value)
    if not text:
        return None
    text = html.unescape(text)
    text = fix_text(text)
    text = unicodedata.normalize("NFC", text)
    text = _ZERO_WIDTH_RE.sub("", text)
    if keep_newlines:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[ \t\f\v]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = "\n".join(line.strip() for line in text.split("\n"))
        text = text.strip()
    else:
        text = _WS_RE.sub(" ", text).strip()
    return text or None


def normalize_name(value: Any) -> str | None:
    return normalize_text(value)


def normalize_title(value: Any) -> str | None:
    return normalize_text(value)


def normalize_location(value: Any) -> str | None:
    return normalize_text(value)


def normalize_skill(value: Any) -> str | None:
    text = normalize_text(value)
    if text is None:
        return None
    # Preserve technical tokens like C++, C#, .NET, Node.js; only trim outer punctuation.
    text = text.strip(" \t\n\r,;|/")
    return text or None
