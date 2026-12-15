# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The client-side names a Client Script, Desk page or Web Page script can use, read from the
installed JavaScript (plan §5.5)."""

from typing import Any, Dict

from lumen_assistant.core.base_tool import BaseTool

DEFAULT_LIMIT = 300
MAX_LIMIT = 1000


class ClientApiReference(BaseTool):
    """frm methods, form events and every app's public JS names."""

    def __init__(self):
        super().__init__()
        self.name = "client_api_reference"
        self.description = (
            "List the client-side names a script can use, read from this site's installed "
            "JavaScript: the methods of a form (frm.set_query, frm.add_custom_button, ...), the "
            "form events, and the frappe.* functions and app namespaces from every app's public "
            "JS. Use it before writing a Client Script or page script instead of guessing a name. "
            "Pass name to check one name or narrow to a prefix such as frappe.db."
        )
        self.category = "Builder checks"
        self.requires_permission = None
        self.inputSchema = {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "A name or prefix: set_query, frm.set_value, frappe.db, my_app.utils.",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT, "default": DEFAULT_LIMIT},
            },
        }

    def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        from lumen_assistant.chat.engine.app_knowledge.references import client_api

        data = client_api()
        name = (arguments.get("name") or "").strip()
        limit = max(1, min(int(arguments.get("limit") or DEFAULT_LIMIT), MAX_LIMIT))
        short = name[4:] if name.startswith("frm.") else name

        def matches(n: str) -> bool:
            return not name or n == short or n.startswith(short) or n.startswith(name)

        frm = [m for m in data["frm_methods"] if matches(m)]
        props = [p for p in data["frm_properties"] if matches(p)]
        events = [e for e in data["form_events"] if matches(e)]
        by_app = {}
        for app, names in data["names_by_app"].items():
            found = [n for n in names if matches(n)]
            if found:
                by_app[app] = found[:limit]
        result = {
            "success": True,
            "frm_methods": frm[:limit],
            "frm_properties": props,
            "form_events": events[:limit],
            "names_by_app": by_app,
        }
        if name:
            result["exists"] = bool(frm or props or events or by_app)
        return result


client_api_reference = ClientApiReference
