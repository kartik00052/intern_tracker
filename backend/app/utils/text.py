import hashlib
from typing import Any

import orjson
from selectolax.lexbor import LexborHTMLParser

from app.utils.text_normalization import normalize_text


def canonical_json_bytes(value: Any) -> bytes:
    return orjson.dumps(value, option=orjson.OPT_SORT_KEYS)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def html_to_text(value: str | None) -> str | None:
    if not value:
        return None
    parser = LexborHTMLParser(value)
    text = parser.text(separator=" ", strip=True)
    return normalize_text(text)


def clean_text(value: Any) -> str | None:
    return normalize_text(value)
