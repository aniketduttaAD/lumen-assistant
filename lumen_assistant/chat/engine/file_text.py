# Lumen Assistant - the text the model reads from a file attachment.
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Pick the shortest faithful text for a file, and cut it at a token cap with a visible note.

Pure logic, no Frappe import, so it can be checked on its own. Files are never sent as base64:
base64 text tokenizes at roughly two to three characters per token, so it costs more than the plain text.
"""

from __future__ import annotations

import csv
import io

TOKEN_CHARS = 4  # rough chars per token for prose and tables
MAX_FILE_TOKENS = 8_000  # per file, per turn: about 32,000 characters
CUT_NOTE = "[Cut off: sent the first {sent} of {total} lines (about {tokens} tokens). The rest was not sent."


def estimate_tokens(text: str) -> int:
    return -(-len(text) // TOKEN_CHARS)


def decode_text(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")


def normalized_csv(raw: str) -> str:
    """The same rows, written with minimal quoting and plain line ends."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row in csv.reader(io.StringIO(raw)):
        writer.writerow(row)
    return out.getvalue()


def shortest(raw: str, alternative: str) -> str:
    """Whichever form has fewer characters, the raw text on a tie."""
    return alternative if len(alternative) < len(raw) else raw


def cap_text(text: str, max_tokens: int = MAX_FILE_TOKENS) -> tuple[str, bool]:
    """Keep whole lines up to the cap. Returns (text, was_cut); a cut text ends with a note for the model."""
    limit = max_tokens * TOKEN_CHARS
    if len(text) <= limit:
        return text, False
    lines = text.splitlines(keepends=True)
    kept, size = [], 0
    for line in lines:
        if size + len(line) > limit:
            break
        kept.append(line)
        size += len(line)
    sent = "".join(kept)
    note = CUT_NOTE.format(sent=len(kept), total=len(lines), tokens=estimate_tokens(sent))
    return sent + "\n" + note + " Tell the user this at the start of your reply.]", True


def sheets_csv(content: bytes) -> str:
    """Every sheet of an .xlsx or .xls workbook as CSV, each under a '## Sheet:' heading."""
    import pandas as pd

    sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=str)
    parts = []
    for name, frame in sheets.items():
        body = frame.fillna("").to_csv(index=False, header=False, lineterminator="\n")
        parts.append(f"## Sheet: {name}\n{body}")
    return "\n".join(parts)
