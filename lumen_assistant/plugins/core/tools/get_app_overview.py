# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""One installed app at a glance: its DocTypes, reports, pages, www routes, workspaces, APIs and
hooks, filtered to what the user may read."""

from typing import Any, Dict

import frappe
from frappe import _

from lumen_assistant.core.base_tool import BaseTool
from lumen_assistant.plugins.core.tools.search_app_knowledge import is_system_manager

MAX_ITEMS = 200


class GetAppOverview(BaseTool):
    """What an installed app adds to the site."""

    def __init__(self):
        super().__init__()
        self.name = "get_app_overview"
        self.description = (
            "Show what one installed app adds: its modules, the DocTypes and reports the user can "
            "read, Desk pages, www routes and workspaces, and for System Managers its whitelisted "
            "methods and hooks. Use it to learn a custom app before answering questions about it."
        )
        self.category = "App knowledge"
        self.requires_permission = None
        self.inputSchema = {
            "type": "object",
            "properties": {"app": {"type": "string", "description": "App name, from list_installed_apps."}},
            "required": ["app"],
        }

    def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        from lumen_assistant.chat.engine import app_knowledge as ak

        app = (arguments.get("app") or "").strip()
        if app not in frappe.get_installed_apps():
            return {"success": False, "error": _("{0} is not installed on this site.").format(app)}
        info = next(a for a in ak.installed_apps() if a["app"] == app)
        modules = info["modules"] or ["-"]

        doctypes = [
            d
            for d in frappe.get_all(
                "DocType",
                filters={"module": ["in", modules], "istable": 0},
                fields=["name", "module", "issingle", "is_submittable"],
                order_by="name asc",
            )
            if frappe.has_permission(d.name, "read")
        ]
        reports = [
            r
            for r in frappe.get_all(
                "Report",
                filters={"module": ["in", modules], "disabled": 0},
                fields=["name", "report_type", "ref_doctype"],
                order_by="name asc",
            )
            if not r.ref_doctype or frappe.has_permission(r.ref_doctype, "read")
        ]
        pages = []
        for p in frappe.get_all("Page", filters={"module": ["in", modules]}, fields=["name", "title"]):
            try:
                if frappe.get_doc("Page", p.name).is_permitted():
                    pages.append(p)
            except Exception:
                continue
        workspaces = frappe.get_all(
            "Workspace", filters={"module": ["in", modules], "public": 1}, fields=["name", "label"]
        )
        result = {
            "success": True,
            "app": info,
            "doctypes": doctypes[:MAX_ITEMS],
            "reports": reports[:MAX_ITEMS],
            "desk_pages": pages[:MAX_ITEMS],
            "www_routes": sorted({r["symbol"] for r in ak.entries_for(app=app, kind="www_page")})[:MAX_ITEMS],
            "workspaces": workspaces[:MAX_ITEMS],
        }
        if is_system_manager():
            result["whitelisted_methods"] = [
                {"method": r["symbol"], "cite": ak.cite(r)} for r in ak.entries_for(app=app, kind="api")
            ][:MAX_ITEMS]
            result["hooks"] = sorted({r["symbol"] for r in ak.entries_for(app=app, kind="hooks")})
        if not ak.entries_for(app=app, kind="module"):
            result["note"] = _("The app index is not built for this app yet; code entries may be missing.")
        return result


get_app_overview = GetAppOverview
