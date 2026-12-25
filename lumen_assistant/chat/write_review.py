# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Check a create or update before the approval card: required fields, links, evidence.

Callers: chat/engine/agent.py before approval_reason. Reads DocType meta and Link existence.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import re

import frappe
from frappe import _

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
URL = re.compile(r"^https?://", re.I)


def review(tool_name: str, arguments: dict | None, evidence: str = "") -> list[str]:
    if tool_name not in ("create_document", "update_document") or not isinstance(arguments, dict):
        return []
    problems: list[str] = []
    for doctype, data, creating in _records(tool_name, arguments):
        problems.extend(_review_one(doctype, data, creating, evidence))
        if len(problems) >= 8:
            break
    return problems


def _records(tool_name: str, arguments: dict) -> list[tuple[str, dict, bool]]:
    creating = tool_name == "create_document"
    rows: list[tuple[str, dict, bool]] = []
    documents = arguments.get("documents")
    if isinstance(documents, list):
        for entry in documents:
            if isinstance(entry, dict) and isinstance(entry.get("doctype"), str):
                data = entry.get("data") if isinstance(entry.get("data"), dict) else {}
                rows.append((entry["doctype"], data, creating))
        return rows
    doctype = arguments.get("doctype")
    if not isinstance(doctype, str) or not doctype:
        return []
    if isinstance(arguments.get("records"), list):
        for entry in arguments["records"]:
            if isinstance(entry, dict):
                data = entry.get("data") if isinstance(entry.get("data"), dict) else entry
                rows.append((doctype, data, creating))
        return rows
    data = arguments.get("data")
    if isinstance(data, dict):
        rows.append((doctype, data, creating))
    elif tool_name == "create_document":
        rows.append((doctype, {}, True))
    return rows


def _review_one(doctype: str, data: dict, creating: bool, evidence: str) -> list[str]:
    if not frappe.db.exists("DocType", doctype):
        return [_("{0} is not a DocType.").format(doctype)]
    try:
        meta = frappe.get_meta(doctype)
    except Exception:
        return []
    problems: list[str] = []
    known = {df.fieldname for df in meta.fields}
    for field in data:
        if field not in known and field not in ("name", "doctype"):
            problems.append(_("Unknown field {0} on {1}.").format(field, doctype))
    if creating:
        for df in meta.fields:
            if not df.reqd or df.fieldtype in ("Section Break", "Column Break", "Tab Break"):
                continue
            if df.fieldname in ("naming_series",) or df.default:
                continue
            value = data.get(df.fieldname)
            if value in (None, "", []):
                problems.append(_("Required field {0} is empty.").format(df.fieldname))
    for df in meta.fields:
        if df.fieldname not in data:
            continue
        value = data.get(df.fieldname)
        if df.fieldtype == "Table" and value is not None and not isinstance(value, list):
            problems.append(_("{0} must be a list of rows.").format(df.fieldname))
        if df.fieldtype == "Link" and isinstance(value, str) and value and df.options:
            if not frappe.db.exists(df.options, value):
                problems.append(_("{0} {1} does not exist.").format(df.options, value))
        if isinstance(value, str) and (EMAIL.match(value) or URL.match(value)):
            if value not in (evidence or ""):
                problems.append(_("{0} was not in the request or earlier results.").format(value))
    return problems
