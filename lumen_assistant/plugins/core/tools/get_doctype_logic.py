# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Everything that runs on a DocType, in one read (plan §5.2): scripts, field conditions,
automations, app hooks and controller code."""

from typing import Any, Optional

import frappe
from frappe import _

from lumen_assistant.core.base_tool import BaseTool
from lumen_assistant.plugins.core.tools.search_app_knowledge import is_system_manager

# (record DocType, link field to the DocType, fields listed, fields only with include_source)
RECORD_KINDS = (
    ("Server Script", "reference_doctype", ["name", "script_type", "doctype_event", "disabled"], ["script"]),
    ("Client Script", "dt", ["name", "view", "enabled"], ["script"]),
    ("Property Setter", "doc_type", ["name", "field_name", "property", "value"], []),
    ("Workflow", "document_type", ["name", "is_active", "workflow_state_field", "states", "transitions"], []),
    ("Notification", "document_type", ["name", "event", "channel", "enabled"], ["condition", "message"]),
    ("Webhook", "webhook_doctype", ["name", "webhook_docevent", "enabled", "request_url"], ["condition"]),
    ("Assignment Rule", "document_type", ["name", "disabled", "rule"], ["assign_condition"]),
    ("Auto Repeat", "reference_doctype", ["name", "frequency", "disabled"], []),
    ("Print Format", "doc_type", ["name", "standard", "disabled", "print_format_type"], ["html"]),
    ("Web Form", "doc_type", ["name", "route", "published"], ["client_script"]),
    ("Report", "ref_doctype", ["name", "report_type", "is_standard", "disabled"], ["query", "report_script"]),
)
HOOK_KEYS = (
    "doctype_js",
    "doctype_list_js",
    "doctype_tree_js",
    "override_doctype_class",
    "override_whitelisted_methods",
    "permission_query_conditions",
    "has_permission",
)
MAX_ROWS = 100


def _records(doctype: str, link: str, value: str, fields: list[str], limit: int = MAX_ROWS) -> list | None:
    """Rows the user may read, or None when they cannot read that kind at all."""
    if not frappe.db.exists("DocType", doctype):
        return []
    meta = frappe.get_meta(doctype)
    fields = [f for f in fields if f == "name" or meta.has_field(f)]
    try:
        return frappe.get_list(doctype, filters={link: value}, fields=fields, limit_page_length=limit)
    except frappe.PermissionError:
        return None


def _workflow_detail(row: dict) -> dict:
    """Child-table states and transitions, which get_list cannot return."""
    detail = dict(row)
    try:
        doc = frappe.get_doc("Workflow", row["name"])
    except Exception:
        return detail
    detail["states"] = [
        {"state": s.state, "doc_status": s.doc_status, "allow_edit": s.allow_edit} for s in (doc.states or [])
    ]
    detail["transitions"] = [
        {
            "state": t.state,
            "action": t.action,
            "next_state": t.next_state,
            "allowed": t.allowed,
            "condition": t.condition,
        }
        for t in (doc.transitions or [])
    ]
    return detail


def _hook_entries(doctype: str) -> dict[str, Any]:
    events = frappe.get_hooks("doc_events") or {}
    out = {
        "doc_events": events.get(doctype) or {},
        "doc_events_all_doctypes": events.get("*") or {},
    }
    for key in HOOK_KEYS:
        value = (frappe.get_hooks(key) or {}).get(doctype)
        if value:
            out[key] = value
    return out


class GetDoctypeLogic(BaseTool):
    """What runs when a record of this DocType is loaded, saved or submitted."""

    def __init__(self):
        super().__init__()
        self.name = "get_doctype_logic"
        self.description = (
            "Show everything that runs on a DocType: its Server and Client Scripts, field "
            "conditions and fetches, Property Setters, Workflow, Notifications, Webhooks, "
            "Assignment Rules, Auto Repeat, naming, Print Formats, Web Forms, Reports, the app "
            "hooks that touch it (doc_events, doctype_js, overrides, permission hooks) and its "
            "controller methods and form script with path:line. Call it before writing a script "
            "for the DocType or debugging one. Set include_source to see script bodies."
        )
        self.category = "Builder checks"
        self.requires_permission = None
        self.inputSchema = {
            "type": "object",
            "properties": {
                "doctype": {"type": "string", "description": "DocType name, e.g. Sales Invoice."},
                "include_source": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include script and template bodies (app file bodies: System Manager only).",
                },
            },
            "required": ["doctype"],
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        from lumen_assistant.chat.engine import app_knowledge as ak
        from lumen_assistant.utils.field_code import code_on_doctype

        doctype = (arguments.get("doctype") or "").strip()
        if not frappe.db.exists("DocType", doctype):
            return {"success": False, "error": _("DocType {0} not found.").format(doctype)}
        if not frappe.has_permission(doctype, "read"):
            return {"success": False, "error": _("You do not have permission to read {0}.").format(doctype)}
        source = bool(arguments.get("include_source"))
        manager = is_system_manager()
        meta = frappe.get_meta(doctype)

        result: dict[str, Any] = {
            "success": True,
            "doctype": doctype,
            "module": meta.module,
            "naming": {"autoname": meta.autoname, "naming_rule": meta.get("naming_rule")},
            "is_submittable": bool(meta.is_submittable),
            "not_permitted": [],
        }
        result["app_hooks"] = _hook_entries(doctype)

        from lumen_assistant.chat.engine.constants import KNOWLEDGE_SECONDARY_APPS

        code = []
        # Put form_script first and custom apps before core/erpnext so custom buttons
        # and overrides are never truncated by TOOL_RESULT_MAX_CHARS.
        for kind in ("form_script", "controller"):
            rows = list(ak.entries_for(kind=kind, symbol=frappe.scrub(doctype)))
            rows.sort(key=lambda r: (r.get("app") in KNOWLEDGE_SECONDARY_APPS, r.get("app") or "", r.get("path") or ""))
            max_rows = 6 if kind == "form_script" else 4
            if not source and len(rows) > max_rows:
                # Keep class-level summaries (which already list all lifecycle hooks & methods)
                # plus the top custom-app rows so total payload stays compact.
                class_rows = [r for r in rows if (r.get("summary") or "").startswith("class ")]
                other_rows = [r for r in rows if not (r.get("summary") or "").startswith("class ")]
                rows = class_rows[:max_rows] + other_rows[: max(0, max_rows - len(class_rows))]
            for row in rows:
                summary = row["summary"] if source else (row["summary"] or "")[:240]
                item = {"cite": ak.cite(row), "kind": kind, "title": row["title"], "summary": summary}
                if source and manager:
                    item["source"] = row["content"]
                code.append(item)
        overrides = (result["app_hooks"].get("override_doctype_class") or [])
        if isinstance(overrides, str):
            overrides = [overrides]
        for dotted in overrides:
            module_path = str(dotted).rsplit(".", 1)[0].replace(".", "/")
            for row in ak.entries_for(kind="controller"):
                path = row.get("path") or ""
                if module_path not in path:
                    continue
                summary = row["summary"] if source else (row["summary"] or "")[:240]
                item = {
                    "cite": ak.cite(row),
                    "kind": "controller",
                    "title": row["title"],
                    "summary": summary,
                    "override": dotted,
                }
                if source and manager:
                    item["source"] = row["content"]
                if item not in code:
                    code.append(item)
        result["app_code"] = code

        rec_limit = MAX_ROWS if source else 12
        for kind, link, fields, code_fields in RECORD_KINDS:
            rows = _records(kind, link, doctype, fields + (code_fields if source else []), limit=rec_limit)
            if rows is None:
                result["not_permitted"].append(kind)
            elif rows:
                if kind == "Workflow":
                    rows = [_workflow_detail(row) for row in rows]
                result[frappe.scrub(kind) + "s"] = rows

        field_code = code_on_doctype(doctype)
        conds = [
            {k: v for k, v in entry.items() if source or k != "code"} for entry in field_code
        ]
        result["field_conditions"] = conds if source else conds[:15]
        fetches = [
            {"field": f.fieldname, "fetch_from": f.fetch_from} for f in meta.fields if f.get("fetch_from")
        ]
        if fetches:
            result["fetch_from"] = fetches if source else fetches[:10]
        if not code and not ak.entries_for(kind="module"):
            result["note"] = _("The app index is not built yet, so app code is missing from this answer.")
        if source and not manager:
            result["source_note"] = _("App file bodies are shown to System Managers only.")
        return result


get_doctype_logic = GetDoctypeLogic
