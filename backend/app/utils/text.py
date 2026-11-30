import hashlib
import re
from typing import Any

import orjson
from selectolax.lexbor import LexborHTMLParser


def canonical_json_bytes(value: Any) -> bytes:
    return orjson.dumps(value, option=orjson.OPT_SORT_KEYS)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def html_to_text(value: str | None) -> str | None:
    if not value:
        return None
    parser = LexborHTMLParser(value)
    text = parser.text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text or "").strip()
    return text or None


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None
