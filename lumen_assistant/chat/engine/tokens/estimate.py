"""One token estimator. It only decides what fits and what to reserve; recorded numbers always
come from the provider. Its error is measured against them and corrected per model."""

import json

import frappe

from lumen_assistant.chat.engine import constants

_RATIO_BOUNDS = (0.7, 1.8)
_RATIO_WEIGHT = 0.2  # weight of the newest observation


def text(value: str | None) -> int:
    """Characters / 4 for Latin text. Scripts outside ASCII use about one token per 1.5 characters."""
    value = value or ""
    if not value:
        return 0
    if value.isascii():
        return len(value) // constants.CHARS_PER_TOKEN + 1
    wide = sum(1 for ch in value if ord(ch) > 0x24F)
    return (len(value) - wide) // constants.CHARS_PER_TOKEN + int(wide / 1.5) + 1


def part(value: dict) -> int:
    if value.get("text"):
        return text(value["text"])
    if value.get("function_call") or value.get("function_response"):
        return text(json.dumps(value, default=str, ensure_ascii=False))
    blob = value.get("inline_data")
    if blob:
        if (blob.get("mime_type") or "").lower() == "application/pdf":
            return constants.TOKENS_PER_PDF_PAGE * (value.get("_pages") or 1)
        return constants.TOKENS_PER_IMAGE
    return 0


def contents(values: list[dict]) -> int:
    return sum(part(p) for c in values for p in c.get("parts") or [])


def request(system: str, values: list[dict], declarations: list[dict]) -> int:
    tools = text(json.dumps(declarations, ensure_ascii=False)) if declarations else 0
    return text(system) + tools + contents(values)


def _key(model: str) -> str:
    return f"lumen_estimate_ratio:{model}"


def ratio(model: str) -> float:
    try:
        return float(frappe.cache.get_value(_key(model)) or 1.0)
    except (TypeError, ValueError):
        return 1.0


def calibrated(model: str, estimated: int) -> int:
    return int(estimated * ratio(model))


def observe(model: str, estimated: int, actual: int) -> None:
    """Move the model's correction towards ``actual / estimated``."""
    if estimated < 500 or actual <= 0:
        return  # too small to say anything about the estimator
    low, high = _RATIO_BOUNDS
    seen = min(high, max(low, actual / estimated))
    frappe.cache.set_value(_key(model), ratio(model) * (1 - _RATIO_WEIGHT) + seen * _RATIO_WEIGHT)
