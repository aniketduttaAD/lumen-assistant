# Lumen Assistant - Files attached in a chat conversation
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The files a user attached anywhere in a conversation, as the model sees them.

Rebuilt each turn from the files linked to the conversation's messages: every file is listed by its
File ID and URL, so a tool can act on it. Only the latest message's files carry their text (capped);
older ones are read on demand with read_file and view_file, so later turns do not re-pay for them.
The text itself is read once per file (engine/file_extract.py).
"""

from __future__ import annotations

import base64
import json

import frappe
from frappe.utils import cint

from lumen_assistant.chat.engine import file_extract, local_ocr
from lumen_assistant.chat.engine.tokens import policy

from .._untrusted import wrap_untrusted

# The image types the composer accepts (ALLOWED_UPLOAD_EXTENSIONS); they reach the model as images.
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")

# Below this much remaining budget a file is listed without text rather than as a stub.
MIN_TEXT_CHARS = 500
# A picture whose read is this short is also sent as an image: the words alone say too little.
SHORT_READ_CHARS = 200
MAX_PAGE_IMAGES = 8  # doubtful PDF page images per turn, across the latest message's PDFs

PREAMBLE = (
    "\n\nThe user attached the files below to their messages in this conversation. "
    "Refer to a file by its File ID when a tool needs it. "
    "Only the latest message's files show their text here; use read_file to read any file, page or "
    "row range, and view_file to look at a picture or a page."
)
READ_MORE = "Read it with read_file and this File ID."
NOT_REPEATED = f"Content: not repeated here. {READ_MORE}"
BEING_IMPORTED = (
    "Content: not included, it is being imported in import session {0}. The import tools show its "
    "columns, sample rows and what the check found."
)
IMPORTED_ELSEWHERE = (
    "Content: not included, the file is held by an import of another conversation. To import it "
    "here, start a new import session for it with start_import_session and this File ID."
)


def _char_budgets() -> tuple[int, int]:
    """(per file, all files) for the latest message's text."""
    return policy.FILE_TOKENS * 4, policy.FILES_TOTAL_TOKENS * 4


def conversation_files_addendum(session_id: str, user: str) -> str:
    """The section of the latest message listing every file of the conversation, or "" if none."""
    files, latest_message = _conversation_files(session_id, user)
    fresh = {f.name for f in files if latest_message and f.attached_to_name == latest_message}
    return files_addendum(files, conversation=session_id, full_text_names=fresh)


def files_addendum(
    files: list,
    conversation: str | None = None,
    full_text_names: set[str] | None = None,
) -> str:
    """The prompt section for these File rows (name, file_name, file_url, file_size), or "".

    With ``conversation``, a session another conversation left open is not named: the assistant
    carried on with one and its old mapping (live, 2026-11-18). start_import_session reuses only a
    session of the same conversation.

    ``full_text_names`` is the set of File names whose text is included. ``None`` (single-message
    callers) includes every file's.
    """
    if not files:
        return ""
    per_file, remaining = _char_budgets()
    blocks = []
    for f in files:
        holding = _import_session(f.name)
        if holding:
            # Checked before reading: text read before the import began stays out too (#34003).
            if conversation and _session_chat(holding) != conversation:
                blocks.append(_describe(f, IMPORTED_ELSEWHERE))
            else:
                blocks.append(_describe(f, BEING_IMPORTED.format(holding)))
            continue
        if full_text_names is not None and f.name not in full_text_names:
            blocks.append(_describe(f, NOT_REPEATED, _status_line(file_extract.get(f.name))))
            continue
        record = file_extract.extract(f.name)
        text = _joined(record)
        allowance = min(per_file, remaining)
        if not text:
            blocks.append(_describe(f, _no_text_note(f.file_name), _status_line(record)))
            continue
        if len(text) > allowance:
            if allowance < MIN_TEXT_CHARS:
                blocks.append(
                    _describe(
                        f, f"Content: not included, over the size limit. {READ_MORE}", _status_line(record)
                    )
                )
                continue
            sent = text[:allowance].rsplit("\n", 1)[0] if "\n" in text[:allowance] else text[:allowance]
            text = (
                f"{sent}\n[Cut off: {len(sent)} of {len(text)} characters shown. {READ_MORE} "
                "Tell the user this at the start of your reply if you answer without reading the rest.]"
            )
        remaining -= len(text)
        blocks.append(_describe(f, f"Content:\n{text}", _status_line(record)))

    listing = "[Files attached in this conversation]\n\n" + "\n\n".join(blocks)
    return PREAMBLE + wrap_untrusted(listing, kind="user_attached_files")


def latest_files(session_id: str, user: str) -> list:
    """The files of the latest user message."""
    files, latest_message = _conversation_files(session_id, user)
    return [f for f in files if latest_message and f.attached_to_name == latest_message]


def latest_images(session_id: str, user: str) -> list[dict]:
    """Pictures of the latest message's files that text alone does not carry: photos and scans read
    with doubt or with few words, and doubtful scanned PDF pages."""
    files, latest_message = _conversation_files(session_id, user)
    parts: list[dict] = []
    pages = 0
    for f in files:
        kind = file_extract.kind_of(f.file_name)
        if f.attached_to_name != latest_message or kind not in ("image", "pdf") or _import_session(f.name):
            continue
        record = file_extract.extract(f.name)
        try:
            if kind == "image":
                if record.confident and len(_joined(record)) >= SHORT_READ_CHARS:
                    continue
                parts.append(_image(local_ocr.model_jpeg(local_ocr.upright_picture(_content(f.name)))))
            elif pages < MAX_PAGE_IMAGES and not record.confident:
                for jpeg in local_ocr.pdf_page_images(_content(f.name), MAX_PAGE_IMAGES - pages):
                    parts.append(_image(jpeg))
                    pages += 1
        except Exception:
            frappe.log_error(title="Lumen Chat file image", message=frappe.get_traceback())
    return parts


def read_file(session_id: str, user: str, args: dict) -> str:
    """The ``read_file`` tool: a page or row range of one file."""
    file_info = _readable_file(session_id, user, args.get("file_id"))
    if isinstance(file_info, str):
        return json.dumps({"error": file_info})
    record = file_extract.extract(file_info.name)
    pages = file_extract.pages(record)
    if not pages:
        return json.dumps({"error": (record and record.error) or "This file has no readable text."})
    if record.method in ("pdf", "ocr"):
        first = max(1, cint(args.get("from_page")) or 1)
        count = max(1, min(cint(args.get("count")) or 3, 20))
        chosen = [p for p in pages if first <= p["n"] < first + count]
        body = "\n\n".join(f"--- Page {p['n']} ---\n{p['text']}" for p in chosen)
        where = f"Pages {first} to {first + count - 1} of {record.page_count}."
    else:
        lines = "\n".join(p["text"] for p in pages).split("\n")
        first = max(1, cint(args.get("from_row")) or 1)
        count = max(1, min(cint(args.get("count")) or 100, 500))
        body = "\n".join(lines[first - 1 : first - 1 + count])
        where = f"Lines {first} to {min(len(lines), first + count - 1)} of {len(lines)}."
    if not body.strip():
        return json.dumps({"error": f"Nothing there. The file has {record.page_count} page(s)."})
    return where + wrap_untrusted(body, kind="user_attached_files")


def view_file(session_id: str, user: str, args: dict) -> tuple[str, list[dict]]:
    """The ``view_file`` tool: (what to tell the model, the picture to attach)."""
    file_info = _readable_file(session_id, user, args.get("file_id"))
    if isinstance(file_info, str):
        return json.dumps({"error": file_info}), []
    kind = file_extract.kind_of(file_info.file_name)
    page = max(1, cint(args.get("page")) or 1)
    try:
        if kind == "image":
            jpeg = local_ocr.model_jpeg(local_ocr.upright_picture(_content(file_info.name)))
        elif kind == "pdf":
            jpeg = local_ocr.render_pdf_page(_content(file_info.name), page)
        else:
            return json.dumps({"error": "Only pictures and PDF pages can be viewed. Use read_file."}), []
    except (ValueError, OSError) as exc:
        return json.dumps({"error": str(exc)}), []
    return f"The picture of {file_info.file_name} (page {page}) follows.", [{"inline_data": _image(jpeg)}]


def _readable_file(session_id: str, user: str, file_id: str | None):
    """The File row the user may read, or why not. Checked on every read."""
    if not file_id:
        return "file_id is required."
    files, _latest = _conversation_files(session_id, user)
    found = next((f for f in files if f.name == file_id), None)
    if not found:
        if not frappe.db.exists("File", file_id) or not frappe.has_permission(
            "File", "read", doc=file_id, user=user
        ):
            return "File not found or you cannot read it."
        found = frappe.db.get_value(
            "File", file_id, ["name", "file_name", "file_url", "file_size"], as_dict=True
        )
    if _import_session(found.name):
        return "This file is being imported. Ask about it through the import session."
    return found


def _content(file_name: str) -> bytes:
    return frappe.get_doc("File", file_name).get_content()


def _image(jpeg: bytes) -> dict:
    return {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}


def _joined(record) -> str:
    pages = file_extract.pages(record)
    if not pages:
        return ""
    if record.method == "pdf" and record.page_count > 1:
        text = "\n\n".join(f"--- Page {p['n']} ---\n{p['text']}" for p in pages)
        if record.page_count > file_extract.MAX_PDF_PAGES:
            text += f"\n[Only the first {file_extract.MAX_PDF_PAGES} of {record.page_count} pages were read.]"
    else:
        text = "\n".join(p["text"] for p in pages)
    if not text.strip():
        return ""
    if not record.confident:
        text = "[Low OCR confidence: some text may be wrong. Check with the user.]\n" + text
    return text


def _file_text(file_info) -> str:
    return _joined(file_extract.extract(file_info.name))


def _status_line(record) -> str:
    if not record:
        return "Status: not read yet"
    if record.status != "Done":
        return f"Status: could not be read ({record.error})"
    if record.method == "pdf":
        return f"Pages: {record.page_count}"
    if record.row_count:
        return f"Rows: {record.row_count}"
    return "Status: read"


def _conversation_files(session_id: str, user: str) -> tuple[list, str | None]:
    # get_all skips permission checks, so both lookups are scoped to the user: a conversation
    # is only ever theirs, and only their own uploads are ever linked to its messages.
    message_names = frappe.get_all(
        "Lumen Chat Message",
        filters={"session_id": session_id, "user": user, "role": "user"},
        pluck="name",
        order_by="creation asc",
        limit_page_length=0,
    )
    if not message_names:
        return [], None

    files = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Lumen Chat Message",
            "attached_to_name": ["in", message_names],
            "owner": user,
        },
        fields=["name", "file_name", "file_url", "file_size", "attached_to_name"],
        order_by="creation asc",
        limit_page_length=0,
    )
    # A file sent twice is one file to the model: keep its first listing, so its ID never shifts.
    first = {}
    for f in files:
        first.setdefault(f.file_url, f)
    return list(first.values()), message_names[-1]


def _import_session(file_name: str):
    from lumen_assistant.utils.import_session import holding_session

    return holding_session(file_name)


def _session_chat(session: str):
    """The Lumen Chat conversation the import session was started in, if any."""
    return frappe.db.get_value("Lumen Import Session", session, "chat_session_id")


def _describe(file_info, content_line: str, status_line: str = "") -> str:
    lines = [
        f"File: {file_info.file_name}",
        f"File ID: {file_info.name}",
        f"File URL: {file_info.file_url}",
        f"Size: {_human_size(file_info.file_size or 0)}",
        status_line,
        content_line,
    ]
    return "\n".join(line for line in lines if line)


def _no_text_note(file_name: str) -> str:
    if (file_name or "").lower().endswith(IMAGE_EXTENSIONS):
        # The image itself rides in the conversation, but a model without vision, or a
        # history window that has dropped that turn, no longer has it.
        return "Content: a picture with no readable text. Call view_file with this File ID to see it."
    return "Content: its text could not be extracted."


def _human_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"
