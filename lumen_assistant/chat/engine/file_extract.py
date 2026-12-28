"""Read an uploaded file's text once, in the background, and keep it with a status.

Text and tables are read directly; digital PDF pages from their text layer; scanned pages and
pictures with local OCR. Nothing here calls a hosted model. A failure is recorded and retried,
never remembered as an empty result.
"""

from __future__ import annotations

import io
import json
import os

import frappe

from lumen_assistant.chat.engine import file_text, local_ocr

RECORD = "Lumen File Text"
MAX_PDF_PAGES = 200
MAX_ATTEMPTS = 3
PAGE_ROWS = 100  # spreadsheet and text "pages" for read_file, in lines
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
SHEET_EXTENSIONS = (".xlsx", ".xls")
TEXT_EXTENSIONS = (".txt", ".csv", ".xml", ".md", ".json")


def kind_of(file_name: str) -> str:
    ext = os.path.splitext((file_name or "").lower())[1]
    if ext == ".pdf":
        return "pdf"
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in SHEET_EXTENSIONS:
        return "sheet"
    if ext == ".docx":
        return "docx"
    if ext in TEXT_EXTENSIONS:
        return "text"
    return "other"


def queue(file_name: str) -> None:
    """Start reading a new upload so it is usually ready before the message is sent."""
    if kind_of(frappe.db.get_value("File", file_name, "file_name")) == "other":
        return
    frappe.enqueue(
        "lumen_assistant.chat.engine.file_extract.extract",
        file_name=file_name,
        queue="short",
        job_id=f"lumen-file-text::{file_name}",
        deduplicate=True,
        enqueue_after_commit=True,
    )


def get(file_name: str) -> frappe._dict | None:
    return frappe.db.get_value(
        RECORD,
        {"file": file_name},
        [
            "name",
            "file_url",
            "status",
            "method",
            "confident",
            "page_count",
            "row_count",
            "attempts",
            "error",
            "pages_json",
        ],
        as_dict=True,
    )


def extract(file_name: str) -> frappe._dict:
    """The record for ``file_name``, reading the file now if it has not been read yet."""
    file_url = frappe.db.get_value("File", file_name, "file_url")
    record = get(file_name)
    # The URL check: re-pointing a File at other bytes must not serve the old text.
    if record and record.file_url == file_url:
        if record.status == "Done" or (record.status == "Failed" and record.attempts >= MAX_ATTEMPTS):
            return record
    attempts = (record.attempts if record and record.file_url == file_url else 0) + 1
    values = {"file_url": file_url, "attempts": attempts, "error": None}
    try:
        file_doc = frappe.get_doc("File", file_name)
        content = file_doc.get_content()
        if isinstance(content, str):
            content = content.encode("utf-8")
        result = _read(file_doc.file_name, content)
        # A photo with no words is a normal result: the model gets the picture instead.
        if result["method"] != "ocr" and not any(p["text"].strip() for p in result["pages"]):
            raise ValueError("No text found in this file.")
        values.update(
            status="Done",
            method=result["method"],
            confident=1 if all(p.get("confident", True) for p in result["pages"]) else 0,
            page_count=result.get("page_count") or len(result["pages"]),
            row_count=result.get("row_count") or 0,
            pages_json=json.dumps(result["pages"], ensure_ascii=False),
        )
    except Exception as exc:
        frappe.log_error(title="Lumen file read", message=f"{file_name}\n{frappe.get_traceback()}")
        values.update(status="Failed", error=str(exc)[:500], pages_json=None, confident=0)
    _write(file_name, values)
    return get(file_name)


def _write(file_name: str, values: dict) -> None:
    name = frappe.db.get_value(RECORD, {"file": file_name}, "name")
    if name:
        frappe.db.set_value(RECORD, name, values)
        return
    try:
        frappe.get_doc({"doctype": RECORD, "file": file_name, **values}).insert(ignore_permissions=True)
    except frappe.DuplicateEntryError:
        frappe.db.set_value(RECORD, file_name, values)  # the upload job got there first


def pages(record) -> list[dict]:
    if not record or record.status != "Done" or not record.pages_json:
        return []
    return json.loads(record.pages_json)


def _read(file_name: str, content: bytes) -> dict:
    kind = kind_of(file_name)
    if kind == "pdf":
        try:
            found, total = local_ocr.ocr_pdf_pages(content, MAX_PDF_PAGES)
            return {
                "method": "pdf",
                "page_count": total,
                "pages": [{"n": p.number, "text": p.text, "confident": p.confident} for p in found],
            }
        except RuntimeError:
            return _pypdf_pages(content)
    if kind == "image":
        reading = local_ocr.ocr_document_bytes(content)
        return {"method": "ocr", "pages": [{"n": 1, "text": reading.text, "confident": reading.confident}]}
    if kind == "docx":
        return {"method": "docx", "pages": _line_pages(docx_text(content))}
    if kind == "sheet":
        text = file_text.sheets_csv(content)
        return {"method": "sheet", "row_count": len(text.splitlines()), "pages": _line_pages(text)}
    if kind == "text":
        text = file_text.decode_text(content)
        if text.count(",") and file_name.lower().endswith(".csv"):
            text = file_text.shortest(text, file_text.normalized_csv(text))
        return {"method": "text", "row_count": len(text.splitlines()), "pages": _line_pages(text)}
    raise ValueError("This type of file cannot be read.")


def _line_pages(text: str) -> list[dict]:
    lines = text.splitlines()
    return [
        {"n": i // PAGE_ROWS + 1, "text": "\n".join(lines[i : i + PAGE_ROWS])}
        for i in range(0, len(lines), PAGE_ROWS)
    ] or [{"n": 1, "text": ""}]


def _pypdf_pages(content: bytes) -> dict:
    """Read a digital PDF with pypdf when the optional OCR extra is not installed."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages = []
    for index, page in enumerate(reader.pages[:MAX_PDF_PAGES], start=1):
        pages.append({"n": index, "text": page.extract_text() or "", "confident": True})
    return {"method": "pdf", "page_count": len(reader.pages), "pages": pages}


def docx_text(content: bytes) -> str:
    """Paragraphs and tables in document order; table rows as ``cell | cell``."""
    from docx import Document
    from docx.table import Table

    out = []
    for block in Document(io.BytesIO(content)).iter_inner_content():
        if isinstance(block, Table):
            out.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows)
        elif block.text.strip():
            out.append(block.text)
    return "\n".join(out)
