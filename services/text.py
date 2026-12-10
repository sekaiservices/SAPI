from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re

from core.config import CONFIG
from core.errors import APIError

ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MARKDOWN_LINK = re.compile(r"!?\[([^\]]+)\]\([^)]*\)")
MARKDOWN_EM = re.compile(r"(\*{1,3}|_{1,3}|`+|~{2})")
MARKDOWN_HEAD = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)


def clean(text: str, max_len: int | None, strip_markdown: bool, collapse_spaces: bool) -> dict:
    if max_len is None:
        max_len = CONFIG.max_text_chars
    max_len = min(max_len, CONFIG.max_text_chars)
    result = ZERO_WIDTH.sub("", text)
    result = CONTROL.sub("", result)
    if strip_markdown:
        result = MARKDOWN_LINK.sub(r"\1", result)
        result = MARKDOWN_HEAD.sub("", result)
        result = MARKDOWN_EM.sub("", result)
        result = re.sub(r"^\s{0,3}>\s?", "", result, flags=re.M)
    if collapse_spaces:
        result = re.sub(r"[^\S\n]+", " ", result)
        result = re.sub(r"\n{3,}", "\n\n", result)
    result = result.strip()
    truncated = len(result) > max_len
    if truncated:
        cut = result[: max(0, max_len - 1)].rstrip()
        space = cut.rfind(" ")
        cut = cut[:space] if space > max_len // 2 else cut
        result = cut + "…"
    return {"text": result, "chars": len(result), "truncated": truncated}


def stats(text: str) -> dict:
    words = len(text.split())
    return {
        "chars": len(text),
        "bytes": len(text.encode("utf-8")),
        "words": words,
        "lines": len(text.splitlines()) if text else 0,
        "reading_minutes": math.ceil(words / 200),
    }


def format_json(data, indent: int, sort_keys: bool) -> dict:
    if isinstance(data, str):
        if len(data) > CONFIG.max_json_bytes:
            raise APIError(413, "payload_too_large", "JSON input is too large.")
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            raise APIError(400, "invalid_json", "The data string is not valid JSON.") from None
    if indent:
        output = json.dumps(data, indent=min(indent, 8), sort_keys=sort_keys, ensure_ascii=False)
    else:
        output = json.dumps(data, separators=(",", ":"), sort_keys=sort_keys, ensure_ascii=False)
    if len(output.encode("utf-8")) > CONFIG.max_json_bytes:
        raise APIError(413, "payload_too_large", "Formatted JSON is too large.")
    return {"json": output, "chars": len(output)}


def digest(text: str, algo: str) -> dict:
    if algo not in {"sha256", "sha512", "md5", "blake2b"}:
        raise APIError(400, "invalid_parameter", "Unsupported hash algorithm.")
    return {"algo": algo, "hex": hashlib.new(algo, text.encode("utf-8")).hexdigest()}


def change_case(text: str, style: str) -> dict:
    words = [w for w in re.split(r"[^A-Za-z0-9]+", text) if w]
    if style == "upper":
        result = text.upper()
    elif style == "lower":
        result = text.lower()
    elif style == "title":
        result = " ".join(w.capitalize() for w in words)
    elif style == "snake":
        result = "_".join(w.lower() for w in words)
    elif style == "kebab":
        result = "-".join(w.lower() for w in words)
    elif style == "camel":
        result = words[0].lower() + "".join(w.capitalize() for w in words[1:]) if words else ""
    elif style == "pascal":
        result = "".join(w.capitalize() for w in words)
    else:
        raise APIError(400, "invalid_parameter", "Unsupported case style.")
    return {"style": style, "text": result}


def base64_transform(text: str, action: str, url_safe: bool) -> dict:
    limit = CONFIG.max_text_chars
    if len(text) > limit:
        raise APIError(400, "invalid_parameter", "Input is too large.")
    if action == "encode":
        raw = text.encode("utf-8")
        result = (base64.urlsafe_b64encode(raw) if url_safe else base64.b64encode(raw)).decode("ascii")
    else:
        try:
            if url_safe:
                result = base64.b64decode(text.replace("-", "+").replace("_", "/"), validate=True)
            else:
                result = base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError):
            raise APIError(400, "invalid_base64", "Input is not valid Base64.") from None
        result = result.decode("utf-8", "replace")
    return {"action": action, "result": result}
