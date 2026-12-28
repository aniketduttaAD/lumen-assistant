# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
The one place that decides whether a tool call waits for the user's approval.

Order matters:

1. Hard rules. These ask whatever the user chose before, "always allow" and
   auto-approve included: the tool's own question, a record that runs code, a
   user, permission, settings or customisation record, a submitted or cancelled
   record, a message leaving the site, and a write whose records cannot be read.
2. "Always allow" for this tool, and read-only tools, run.
3. Auto-approve runs any other write, unless the tool is privileged.
4. Everything else asks.

A batch (``documents`` or ``records``) is judged record by record: one entry that
needs a card makes the whole call need one.

MCP clients ask for approval on their own side; this applies to Lumen Chat.
"""

import frappe
from frappe import _

# Records that change who can do what, or how the whole site behaves, that the
# module-based classification does not already mark.
SENSITIVE_DOCTYPES = frozenset(
    {
        "Role",
        "Role Profile",
        "User",
        "User Permission",
        "Email Account",
        "Email Domain",
        "Social Login Key",
        "Connected App",
        "Data Import",
        "Auto Repeat",
        "Client Script",
        "Server Script",
        "Webhook",
        "Scheduled Job Type",
        "Custom HTML Block",
        "Website Theme",
        "Website Script",
        "DocPerm",
        "Custom DocPerm",
        "Workflow",
        "DocType",
        "Module Def",
        "System Settings",
        "Lumen Settings",
        "Lumen Chat Settings",
        "Customer",
        "Supplier",
        "Stock Entry",
    }
)
# Callers: approval_reason via chat/engine/tools.py and agent.py. Reads tool args and DocType names. No other always-ask union exists.
SENSITIVE_KINDS = frozenset({"user_admin", "customisation"})

# Tools that send a message out of the site. They always ask, so text in a file, an email or a web
# page cannot get something sent through an earlier "always allow".
OUTBOUND_TOOLS = frozenset({"send_email", "reply_to_helpdesk_ticket", "send_crm_email"})

_BATCH_KEYS = ("documents", "records")


def approval_reason(tool, args: dict, *, read_only: bool, preference: str | None, auto: bool) -> dict | None:
    """The interrupt reason when this call needs the user's approval, else None."""
    question = None
    try:
        question = tool.confirmation(args)
    except Exception:
        question = None

    facts, risk = ({}, None) if read_only else _assess(tool.name, args)
    if not risk and tool.name in OUTBOUND_TOOLS:
        risk = "outbound_message"
    from lumen_assistant.chat.write_policy import (
        chat_mode,
        mutating_tools,
        session_auto_approve_allowed,
        target_doctype,
    )

    auto_all = chat_mode() == "Auto-approve all changes"
    # A write that names no DocType cannot be classified. Ask unless the site explicitly allows every change.
    if not risk and tool.name in mutating_tools() and not target_doctype(args) and not (auto_all and auto):
        risk = "unscoped_write"
    hard = bool(risk or (question and not (auto_all and auto)))

    if not hard:
        if (preference == "always_allow" and session_auto_approve_allowed()) or read_only:
            return None
        if auto and not _is_privileged(tool):
            return None
        if auto_all and auto:
            return None

    reason = {
        "type": "approval",
        "action": question or _("Run {0}").format(tool.name.replace("_", " ")),
        **facts,
    }
    if risk:
        reason["risk"] = risk
        # The card must not offer "always allow" as if it would stop this asking.
        reason["always_asks"] = True
    if tool.name == "update_document":
        before = stored_values(args)
        if before:
            reason["before"] = before
    return reason


# What the card shows as "was": enough for a large batch without bloating the saved pause.
BEFORE_MAX_RECORDS = 50
BEFORE_MAX_CHARS = 500


def stored_values(args: dict) -> dict[str, dict]:
    """``{record name: {field: stored value}}`` for the plain fields an update writes.

    Only what the user may read: record permission, field levels and Lumen's sensitive fields
    apply as they do for ``get_document``. Anything that cannot be read is left out.
    """
    entries = args.get("documents") or [args]
    if not isinstance(entries, list):
        return {}
    found: dict[str, dict] = {}
    for entry in entries[:BEFORE_MAX_RECORDS]:
        try:
            values = _stored_record(
                entry.get("doctype") or args.get("doctype"), entry.get("name"), entry.get("data")
            )
        except Exception:
            frappe.logger("lumen_assistant").warning("approval: could not read stored values", exc_info=True)
            continue
        if values:
            found[entry["name"]] = values
    return found


def _stored_record(doctype, name, data, max_chars: int | None = BEFORE_MAX_CHARS) -> dict:
    if not (isinstance(doctype, str) and isinstance(name, str) and name and isinstance(data, dict)):
        return {}
    from lumen_assistant.core.security_config import validate_document_access
    from lumen_assistant.utils.permissions import readable_doc_dict

    access = validate_document_access(frappe.session.user, doctype, name, "read")
    if not access.get("success"):
        return {}
    meta = frappe.get_meta(doctype)
    stored = readable_doc_dict(frappe.get_doc(doctype, name), access["role"])
    values = {}
    for field in data:
        df = meta.get_field(field)
        if not df or df.fieldtype in ("Password", "Table", "Table MultiSelect") or field not in stored:
            continue
        value = stored[field]
        values[field] = "" if value is None else str(value)[:max_chars]
    return values


# Field types whose stored value can be written back as text exactly as it was read.
UNDOABLE_FIELDTYPES = frozenset(
    "Data|Small Text|Text|Long Text|Int|Float|Currency|Percent|Check|Select|Link|Dynamic Link|"
    "Date|Datetime|Time|Rating|Duration".split("|")
)
UNDO_MAX_CHARS = 5_000


def undo_values(args: dict) -> dict | None:
    """``{field: stored value}`` of a draft record for every field an update writes, or None when
    any of them could not be put back exactly, so no half Undo is offered."""
    doctype, name, data = args.get("doctype"), args.get("name"), args.get("data")
    if not (isinstance(data, dict) and data) or args.get("documents"):
        return None
    try:
        values = _stored_record(doctype, name, data, max_chars=None)
        if set(values) != set(data) or frappe.db.get_value(doctype, name, "docstatus"):
            return None
        meta = frappe.get_meta(doctype)
    except Exception:
        frappe.logger("lumen_assistant").warning("undo: could not read stored values", exc_info=True)
        return None
    for field, value in values.items():
        if meta.get_field(field).fieldtype not in UNDOABLE_FIELDTYPES or len(value) > UNDO_MAX_CHARS:
            return None
    return values


def _is_privileged(tool) -> bool:
    try:
        from lumen_assistant.utils.tool_category_detector import detect_tool_category

        return detect_tool_category(tool) == "privileged"
    except Exception:
        return True


def _assess(tool_name: str, args) -> tuple[dict, str | None]:
    """(facts for the card, the hard rule that applies or None) for a write."""
    records = _records(args)
    if records is None:
        return {}, "unreadable"

    facts: dict = {}
    risk = None
    for record in records:
        found, found_risk = _assess_one(tool_name, record)
        for key, value in found.items():
            # For flags, any record being true makes the call true.
            facts[key] = facts.get(key) or value
        if found_risk and (risk is None or found_risk == "customisation"):
            risk = found_risk
            if "doctype_kind" in found:
                facts["doctype_kind"] = found["doctype_kind"]
    if len(records) > 1 or any(key in (args or {}) for key in _BATCH_KEYS):
        facts["bulk"] = True
    return facts, risk


def _records(args) -> list[dict] | None:
    """The call as one single-record input per record it writes; None if that can't be told."""
    if not isinstance(args, dict):
        return None
    batches = [key for key in _BATCH_KEYS if args.get(key) not in (None, "", [], {})]
    if not batches:
        return [args]
    records = []
    for key in batches:
        entries = args[key]
        if not isinstance(entries, list):
            return None
        for entry in entries:
            if not isinstance(entry, dict):
                return None
            doctype = entry.get("doctype") or args.get("doctype")
            data = entry.get("data", None if key == "documents" else entry)
            if not isinstance(doctype, str) or not doctype:
                return None
            record = {"doctype": doctype, "data": data if isinstance(data, dict) else {}}
            if entry.get("name"):
                record["name"] = entry["name"]
            if args.get("submit"):
                record["submit"] = args["submit"]
            records.append(record)
    return records


def _assess_one(tool_name: str, record: dict) -> tuple[dict, str | None]:
    from lumen_assistant.utils.change_facts import change_facts
    from lumen_assistant.utils.code_checks import CODE_DOCTYPES

    doctype = record.get("doctype")
    if not doctype:
        # Tools whose inputs name no record type (nothing to classify).
        return {}, None
    if not isinstance(doctype, str):
        return {}, "unreadable"
    # The database ignores case, so "server script" writes a Server Script.
    stored = frappe.db.get_value("DocType", doctype, "name")
    if not stored:
        return {}, "unreadable"
    record = {**record, "doctype": stored}
    facts = change_facts(tool_name, record)
    if stored in CODE_DOCTYPES:
        return facts, "customisation"
    if not facts:
        return facts, "unreadable"
    from lumen_assistant.core.security_config import policy_doctypes

    if stored in policy_doctypes("always_ask_doctypes"):
        return facts, "admin_policy"
    if facts.get("target_submitted"):
        return facts, "submitted"
    if facts.get("outbound_message"):
        return facts, "outbound"
    if (
        stored in SENSITIVE_DOCTYPES
        or facts.get("doctype_kind") in SENSITIVE_KINDS
        or frappe.get_meta(stored).issingle
    ):
        return facts, "sensitive"
    return facts, None
