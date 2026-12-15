# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""List the apps installed on this site: title, description, version and modules."""

from typing import Any, Dict

from lumen_assistant.core.base_tool import BaseTool


class ListInstalledApps(BaseTool):
    """Every installed app, custom apps first, then Frappe, ERPNext and Lumen."""

    def __init__(self):
        super().__init__()
        self.name = "list_installed_apps"
        self.description = (
            "List the apps installed on this site (custom apps first, then Frappe and ERPNext) with "
            "each app's title, description, version and modules. Use it to learn what a custom app "
            "is for before searching its code with search_app_knowledge or get_app_overview."
        )
        self.category = "App knowledge"
        self.requires_permission = None
        self.inputSchema = {"type": "object", "properties": {}}

    def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        from lumen_assistant.chat.engine.app_knowledge import installed_apps

        return {"success": True, "apps": installed_apps()}


list_installed_apps = ListInstalledApps
