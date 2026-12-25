# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Durable customisation change log and rollback.

Callers: chat/engine/tools.py after customisation writes; hooks scheduler expire_proposals.
Writes Lumen Change Log and Lumen Proposed Change.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, now_datetime

CUSTOMISATION = frozenset(
    {
        "Custom Field",
        "Property Setter",
        "Print Format",
        "Letter Head",
        "Client Script",
        "Server Script",
        "Workspace",
        "Notification",
        "Web Form",
        "Workflow",
    }
)
TTL_DAYS = 14
PENDING_CAP = 50
ALWAYS_WAIT = frozenset({"Client Script", "Server Script", "Web Form", "Notification", "Workflow"})


def autonomy() -> str:
    try:
        value = frappe.db.get_single_value("Lumen Chat Settings", "customisation_autonomy")
    except Exception:
        value = None
    return value if value in ("Approve each change", "Apply skill-covered") else "Apply skill-covered"


def maybe_queue(tool_name: str, arguments: dict) -> dict | None:
    """Queue a customisation instead of applying it. Returns the tool result, or None to apply."""
    if tool_name not in ("create_document", "update_document", "delete_document"):
        return None
    doctype = (arguments or {}).get("doctype")
    if doctype not in CUSTOMISATION:
        return None
    if not frappe.db.exists("DocType", "Lumen Proposed Change"):
        return None
    must_wait = doctype in ALWAYS_WAIT or autonomy() == "Approve each change"
    if not must_wait:
        return None
    pending = frappe.db.count("Lumen Proposed Change", {"status": "Pending"})
    if pending >= PENDING_CAP:
        return {"success": False, "error": _("Too many customisation proposals are waiting.")}
    action = {"create_document": "Create", "update_document": "Update", "delete_document": "Delete"}[tool_name]
    record = {
        "doctype": doctype,
        "action": action,
        "name": arguments.get("name"),
        "data": arguments.get("data") or {},
    }
    records_json = json.dumps([record], default=str, sort_keys=True)
    key = frappe.generate_hash(records_json, length=16)
    existing = frappe.db.get_value("Lumen Proposed Change", {"status": "Pending", "idempotency_key": key}, "name")
    if existing:
        return {
            "success": True,
            "queued": True,
            "proposal": existing,
            "message": _("This change is already waiting for a System Manager to approve it."),
        }
    preview = f"<p>{frappe.utils.escape_html(action)} {frappe.utils.escape_html(doctype)}</p><pre>{frappe.utils.escape_html(records_json[:2000])}</pre>"
    payload = {
            "doctype": "Lumen Proposed Change",
            "status": "Pending",
            "summary": f"{action} {doctype}",
            "records_json": records_json,
            "idempotency_key": key,
        }
    if frappe.db.has_column("Lumen Proposed Change", "preview_html"):
        payload["preview_html"] = preview
    doc = frappe.get_doc(payload)
    doc.insert(ignore_permissions=True)
    return {
        "success": True,
        "queued": True,
        "proposal": doc.name,
        "message": _("This change is waiting for a System Manager to approve it."),
    }


def record_change(tool_name: str, arguments: dict, result_text: str, before: dict | None = None) -> None:
    if tool_name not in ("create_document", "update_document", "delete_document"):
        return
    doctype = (arguments or {}).get("doctype")
    if doctype not in CUSTOMISATION:
        return
    if not frappe.db.exists("DocType", "Lumen Change Log"):
        return
    try:
        result = json.loads(result_text) if isinstance(result_text, str) else (result_text or {})
    except ValueError:
        result = {}
    name = (result.get("name") if isinstance(result, dict) else None) or (arguments or {}).get("name")
    action = {"create_document": "Create", "update_document": "Update", "delete_document": "Delete"}[tool_name]
    after = None
    if action != "Delete" and name and frappe.db.exists(doctype, name):
        after = frappe.get_doc(doctype, name).as_dict()
    if action == "Create" and after and not name:
        name = after.get("name")
    frappe.get_doc(
        {
            "doctype": "Lumen Change Log",
            "action": action,
            "target_doctype": doctype,
            "target_name": name or "",
            "before_json": json.dumps(before, default=str) if before else "",
            "after_json": json.dumps(after, default=str) if after else "",
            "user": frappe.session.user,
        }
    ).insert(ignore_permissions=True)


def snapshot_before(tool_name: str, arguments: dict) -> dict | None:
    doctype = (arguments or {}).get("doctype")
    name = (arguments or {}).get("name")
    if tool_name not in ("update_document", "delete_document") or doctype not in CUSTOMISATION or not name:
        return None
    if not frappe.db.exists(doctype, name):
        return None
    return frappe.get_doc(doctype, name).as_dict()


@frappe.whitelist(methods=["POST"])
def rollback(change: str) -> dict:
    frappe.only_for("System Manager")
    if not frappe.db.exists("Lumen Change Log", change):
        frappe.throw(_("Change not found"))
    row = frappe.get_doc("Lumen Change Log", change)
    if row.rolled_back:
        frappe.throw(_("This change was already rolled back."))
    doctype, name = row.target_doctype, row.target_name
    if row.action == "Create" and name and frappe.db.exists(doctype, name):
        frappe.delete_doc(doctype, name, ignore_permissions=True)
    elif row.action in ("Update", "Delete") and row.before_json:
        before = json.loads(row.before_json)
        before.pop("modified", None)
        if frappe.db.exists(doctype, name):
            doc = frappe.get_doc(doctype, name)
            doc.update(before)
            doc.save(ignore_permissions=True)
        else:
            doc = frappe.get_doc(before)
            doc.insert(ignore_permissions=True)
    row.db_set("rolled_back", 1)
    frappe.get_doc(
        {
            "doctype": "Lumen Change Log",
            "action": "Rollback",
            "target_doctype": doctype,
            "target_name": name,
            "before_json": row.after_json,
            "after_json": row.before_json,
            "user": frappe.session.user,
        }
    ).insert(ignore_permissions=True)
    return {"success": True, "change": change}


@frappe.whitelist(methods=["POST"])
def approve_proposal(name: str) -> dict:
    frappe.only_for("System Manager")
    proposal = frappe.get_doc("Lumen Proposed Change", name)
    if proposal.status != "Pending":
        frappe.throw(_("Only a pending proposal can be approved."))
    proposal.status = "Applying"
    proposal.approved_by = frappe.session.user
    proposal.save(ignore_permissions=True)
    savepoint = "lumen_proposal_apply"
    frappe.db.savepoint(savepoint)
    try:
        payload = json.loads(proposal.records_json or "[]")
        for record in payload:
            _apply_record(record)
        proposal.status = "Applied"
        proposal.save(ignore_permissions=True)
    except Exception as exc:
        frappe.db.rollback(save_point=savepoint)
        proposal.status = "Failed"
        proposal.error = str(exc)[:500]
        proposal.save(ignore_permissions=True)
        raise
    return {"success": True, "name": name}


@frappe.whitelist(methods=["POST"])
def reject_proposal(name: str, reason: str = "") -> dict:
    frappe.only_for("System Manager")
    proposal = frappe.get_doc("Lumen Proposed Change", name)
    if proposal.status != "Pending":
        frappe.throw(_("Only a pending proposal can be rejected."))
    proposal.status = "Rejected"
    proposal.rejected_reason = (reason or "")[:500]
    proposal.save(ignore_permissions=True)
    return {"success": True}


def expire_proposals() -> None:
    if not frappe.db.exists("DocType", "Lumen Proposed Change"):
        return
    cutoff = add_days(now_datetime(), -TTL_DAYS)
    for name in frappe.get_all(
        "Lumen Proposed Change",
        filters={"status": "Pending", "creation": ["<", cutoff]},
        pluck="name",
    ):
        frappe.db.set_value("Lumen Proposed Change", name, "status", "Expired")


def _apply_record(record: dict) -> None:
    doctype = record.get("doctype")
    action = record.get("action") or "Create"
    data = record.get("data") or {}
    name = record.get("name")
    if action == "Create":
        doc = frappe.get_doc({"doctype": doctype, **data})
        doc.insert()
        record_change("create_document", {"doctype": doctype, "data": data}, json.dumps({"name": doc.name}))
        return
    if action == "Update" and name:
        before = snapshot_before("update_document", {"doctype": doctype, "name": name})
        doc = frappe.get_doc(doctype, name)
        doc.update(data)
        doc.save()
        record_change("update_document", {"doctype": doctype, "name": name}, json.dumps({"name": name}), before)
        return
    if action == "Delete" and name:
        before = snapshot_before("delete_document", {"doctype": doctype, "name": name})
        frappe.delete_doc(doctype, name)
        record_change("delete_document", {"doctype": doctype, "name": name}, "{}", before)
