# Lumen Assistant - pull customer, address, delivery date and item rows from a business document.
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Turn OCR (or PDF text layer) words into a short summary: the fields the assistant needs and the item table.

Words are (text, x0, y0, x1, y1). Pure logic, no Frappe import, so it can be checked on its own.
When nothing looks like an order or delivery note, callers fall back to the plain text.
"""

from __future__ import annotations

import re

HEADER_WORDS = {
    "item", "items", "description", "desc", "qty", "quantity", "rate", "price",
    "amount", "uom", "unit", "hsn", "sku", "code", "no", "sr",
}
STOP_ROW = re.compile(r"\b(sub\s*total|total|grand\s*total|amount\s*in\s*words|terms|remarks|signature)\b", re.I)
LABELS = {
    "customer": re.compile(r"^\s*(?:customer|client|bill\s*to|sold\s*to)(?:\s*name)?\s*[:\-]?\s*(.*)$", re.I),
    "address": re.compile(r"^\s*(?:delivery\s*address|shipping\s*address|ship\s*to|deliver\s*to|address)\s*[:\-]?\s*(.*)$", re.I),
    "delivery_date": re.compile(r"^\s*(?:delivery\s*date|date\s*of\s*delivery|delivery\s*on|deliver\s*on|dispatch\s*date)\s*[:\-]?\s*(.*)$", re.I),
}
ANY_LABEL = re.compile(
    r"^\s*(customer|client|bill\s*to|sold\s*to|delivery|shipping|ship\s*to|deliver\s*to|address|date|phone|gstin|invoice|order)\b",
    re.I,
)
DATE = re.compile(
    r"\b(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4})\b"
)
MAX_ADDRESS_LINES = 3
MAX_ITEMS = 200


def _height(words) -> float:
    heights = sorted(w[4] - w[2] for w in words)
    return heights[len(heights) // 2] or 1.0


def rows_from_words(words) -> list[list[tuple]]:
    """Group words into visual rows (top to bottom), each row left to right."""
    if not words:
        return []
    tolerance = 0.6 * _height(words)
    rows, current, centre = [], [], 0.0
    for word in sorted(words, key=lambda w: ((w[2] + w[4]) / 2, w[1])):
        y = (word[2] + word[4]) / 2
        if current and abs(y - centre) > tolerance:
            rows.append(sorted(current, key=lambda w: w[1]))
            current = []
        centre = y if not current else (centre * len(current) + y) / (len(current) + 1)
        current.append(word)
    if current:
        rows.append(sorted(current, key=lambda w: w[1]))
    return rows


def row_text(row) -> str:
    return " ".join(w[0] for w in row)


def _header(rows):
    for index, row in enumerate(rows):
        tokens = {re.sub(r"[^a-z]", "", w[0].lower()) for w in row}
        if len(tokens & HEADER_WORDS) >= 2:
            return index
    return None


def _items(rows):
    index = _header(rows)
    if index is None:
        return [], []
    header = rows[index]
    columns = [w[0].strip(":").lower() for w in header]
    centres = [(w[1] + w[3]) / 2 for w in header]
    items = []
    for row in rows[index + 1:]:
        if STOP_ROW.search(row_text(row)) or len(items) >= MAX_ITEMS:
            break
        cells = [[] for _ in columns]
        for word in row:
            centre = (word[1] + word[3]) / 2
            nearest = min(range(len(centres)), key=lambda i: abs(centres[i] - centre))
            cells[nearest].append(word[0])
        values = [" ".join(c) for c in cells]
        if sum(1 for v in values if v) >= 2:
            items.append(values)
    return columns, items


def _value_after_label(rows, index, key, match) -> str:
    value = (match.group(1) or "").strip()
    if value:
        return value
    if index + 1 < len(rows):
        nxt = row_text(rows[index + 1]).strip()
        if nxt and not ANY_LABEL.match(nxt):
            return nxt
    return ""


def _address(rows, index, first) -> str:
    lines = [first] if first else []
    for row in rows[index + 1:index + 1 + MAX_ADDRESS_LINES + 1]:
        text = row_text(row).strip()
        if not text or ANY_LABEL.match(text) or _header_row(row) or STOP_ROW.search(text):
            break
        lines.append(text)
    return ", ".join(lines[:MAX_ADDRESS_LINES])


def _header_row(row) -> bool:
    tokens = {re.sub(r"[^a-z]", "", w[0].lower()) for w in row}
    return len(tokens & HEADER_WORDS) >= 2


def summarize(words) -> dict:
    rows = rows_from_words(words)
    found = {"customer": "", "address": "", "delivery_date": ""}
    for index, row in enumerate(rows):
        text = row_text(row)
        for key, pattern in LABELS.items():
            if found[key]:
                continue
            match = pattern.match(text)
            if not match:
                continue
            if key == "address":
                found[key] = _address(rows, index, (match.group(1) or "").strip())
            else:
                found[key] = _value_after_label(rows, index, key, match)
            if key == "customer":
                found[key] = re.split(r"\s{2,}|\s+(?=(?:Date|Address|Delivery|Phone|GSTIN)\b)", found[key])[0].strip()
    if not found["delivery_date"]:
        for index, row in enumerate(rows):
            if re.search(r"deliver", row_text(row), re.I):
                match = DATE.search(" ".join(row_text(r) for r in rows[index:index + 2]))
                if match:
                    found["delivery_date"] = match.group(1)
                    break
    columns, items = _items(rows)
    return {**found, "columns": columns, "items": items}


def to_text(summary: dict) -> str:
    """Compact text for the model. Empty when the document has none of the fields or a table."""
    if not any(summary.get(k) for k in ("customer", "address", "delivery_date")) and not summary.get("items"):
        return ""
    lines = []
    for key, label in (("customer", "Customer"), ("address", "Address"), ("delivery_date", "Delivery date")):
        if summary.get(key):
            lines.append(f"{label}: {summary[key]}")
    if summary.get("items"):
        lines.append("Items:")
        lines.append(" | ".join(summary["columns"]))
        lines.extend(" | ".join(row) for row in summary["items"])
    return "\n".join(lines)


def plain_text(words) -> str:
    return "\n".join(row_text(r) for r in rows_from_words(words))


def document_text(words) -> str:
    """The full text, row by row. An order's rows already hold its fields and items, so no separate
    summary is added: the same content is sent once."""
    return plain_text(words)


CONFIDENT_MEAN = 0.90  # mean recognition score per line
LOW_LINE = 0.60  # a line under this is doubtful
MAX_LOW_SHARE = 0.10  # more doubtful lines than this and the read is not confident


def is_confident(scores) -> bool:
    """True when the OCR read is good enough to replace the original file for the model."""
    values = [float(s) for s in scores]
    if not values:
        return False
    low = sum(1 for s in values if s < LOW_LINE)
    return sum(values) / len(values) >= CONFIDENT_MEAN and low <= MAX_LOW_SHARE * len(values)


FIELD_KEYS = ("customer", "address", "delivery_date")


def is_order(summary: dict) -> bool:
    """An item table, or at least two of the customer, address and delivery-date fields."""
    fields = sum(1 for key in FIELD_KEYS if summary.get(key))
    return bool(summary.get("items")) or fields >= 2
