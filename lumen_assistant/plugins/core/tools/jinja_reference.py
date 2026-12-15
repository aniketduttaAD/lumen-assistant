# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The globals and filters a Print Format, Notification, Email Template or Web Page template can
use, read from this site's Jinja environment (plan §5.5)."""

from typing import Any, Dict

from lumen_assistant.core.base_tool import BaseTool

DEFAULT_LIMIT = 300
MAX_LIMIT = 1000


class JinjaReference(BaseTool):
    """Names from frappe.get_jenv(): Frappe's own plus every app's jinja hook."""

    def __init__(self):
        super().__init__()
        self.name = "jinja_reference"
        self.description = (
            "List the globals (frappe.format_value, frappe.db.get_value, an app's jinja methods) and "
            "filters a Jinja template on this site can use, read from the site's own Jinja "
            "environment. Use it before writing a Print Format, Notification, Email Template or Web "
            "Page template. Pass name to check one name or narrow to a prefix."
        )
        self.category = "Builder checks"
        self.requires_permission = None
        self.inputSchema = {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "A name or prefix, e.g. frappe.utils or format_value.",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT, "default": DEFAULT_LIMIT},
            },
        }

    def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        from lumen_assistant.chat.engine.app_knowledge.references import jinja_names

        data = jinja_names()
        name = (arguments.get("name") or "").strip()
        limit = max(1, min(int(arguments.get("limit") or DEFAULT_LIMIT), MAX_LIMIT))

        def matches(n: str) -> bool:
            return not name or n == name or n.startswith(name + ".") or n.startswith(name)

        globals_ = [g for g in data["globals"] if matches(g)]
        filters = [f for f in data["filters"] if matches(f)]
        result = {
            "success": True,
            "globals": globals_[:limit],
            "filters": filters[:limit],
            "truncated": len(globals_) > limit or len(filters) > limit,
            "rules": [
                "Print Formats get doc (the record) and frappe; Notifications get doc and nowdate.",
                "Jinja runs in Frappe's safe environment: no imports, no attribute starting with _.",
            ],
        }
        if name:
            result["exists"] = bool(globals_ or filters)
        return result


jinja_reference = JinjaReference
