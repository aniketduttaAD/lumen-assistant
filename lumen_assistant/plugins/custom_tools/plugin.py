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
Custom Tools Plugin for external app integration.

Discovers tools from other Frappe apps via the ``assistant_tools`` hook.
Actual loading happens in ToolRegistry._get_external_tools; this plugin is
the enable/disable bridge and admin summary surface.
"""

from typing import Any, Dict, List

import frappe
from frappe import _

from lumen_assistant.plugins.base_plugin import BasePlugin


class CustomToolsPlugin(BasePlugin):
    """Bridge for external apps that register tools through ``assistant_tools`` hooks."""

    def __init__(self):
        super().__init__()
        self._external_tools = []
        self._discovery_stats = {}

    def get_info(self) -> Dict[str, Any]:
        return {
            "name": "custom_tools",
            "display_name": "Custom Tools",
            "description": "External app tool integration via assistant_tools hooks",
            "version": "1.0.0",
            "author": "Aniket Dutta",
            "category": "Integration",
            "dependencies": [],
            "requires_restart": False,
            "external_integration": True,
        }

    def get_tools(self) -> List[str]:
        """Return hook tool module names for discovery stats (not filesystem modules)."""
        try:
            if not hasattr(frappe, "get_hooks"):
                return []

            assistant_tools = frappe.get_hooks("assistant_tools") or []
            external_tools = []
            for tool_path in assistant_tools:
                try:
                    parts = tool_path.split(".")
                    if len(parts) >= 2:
                        external_tools.append(parts[-2])
                except Exception as e:
                    frappe.logger("custom_tools_plugin").warning(
                        f"Failed to parse tool path '{tool_path}': {e}"
                    )

            self._external_tools = external_tools
            self._update_discovery_stats()
            return external_tools

        except Exception as e:
            frappe.logger("custom_tools_plugin").error(f"Failed to discover external tools: {str(e)}")
            return []

    def _update_discovery_stats(self):
        try:
            if not hasattr(frappe, "get_hooks"):
                self._discovery_stats = {
                    "external_apps": [],
                    "external_app_count": 0,
                    "external_tool_count": 0,
                    "total_tools_from_hooks": 0,
                }
                return

            assistant_tools = frappe.get_hooks("assistant_tools") or []
            external_apps = set()
            for tool_path in assistant_tools:
                try:
                    app_name = tool_path.split(".")[0]
                    if app_name != "lumen_assistant":
                        external_apps.add(app_name)
                except Exception:
                    pass

            self._discovery_stats = {
                "external_apps": list(external_apps),
                "external_app_count": len(external_apps),
                "external_tool_count": len(self._external_tools),
                "total_tools_from_hooks": len(assistant_tools),
            }
        except Exception as e:
            frappe.logger("custom_tools_plugin").warning(f"Failed to update discovery stats: {str(e)}")

    def get_capabilities(self) -> Dict[str, Any]:
        return {
            "external_discovery": {
                "hooks_based": True,
                "multi_app_support": True,
            },
            "integration": {
                "hook": "assistant_tools",
                "loaded_by": "ToolRegistry._get_external_tools",
            },
        }

    def validate_environment(self) -> tuple[bool, str]:
        try:
            from lumen_assistant.core.tool_registry import get_tool_registry
            from lumen_assistant.utils.plugin_manager import get_plugin_manager

            get_tool_registry()
            get_plugin_manager()
            return True, None
        except Exception as e:
            return False, f"Environment validation failed: {str(e)}"

    def on_enable(self):
        try:
            frappe.logger("custom_tools_plugin").info("Custom Tools plugin enabled")
            from lumen_assistant.core.tool_registry import get_tool_registry

            get_tool_registry().refresh_tools()
            self.get_tools()
        except Exception as e:
            frappe.logger("custom_tools_plugin").error(f"Error enabling plugin: {str(e)}")

    def on_disable(self):
        try:
            frappe.logger("custom_tools_plugin").info("Custom Tools plugin disabled")
            from lumen_assistant.core.tool_registry import get_tool_registry

            get_tool_registry().refresh_tools()
        except Exception as e:
            frappe.logger("custom_tools_plugin").error(f"Error disabling plugin: {str(e)}")

    def get_external_app_summary(self) -> Dict[str, Any]:
        try:
            from lumen_assistant.utils.plugin_manager import get_plugin_manager

            all_tools = get_plugin_manager().get_all_tools()
            external_apps = {}
            for tool_name, tool in all_tools.items():
                source = getattr(tool, "source_app", None) or getattr(tool, "plugin_name", "")
                if getattr(tool, "plugin_name", "") != "custom_tools" and source in (
                    "lumen_assistant",
                    "core",
                    "custom_tools",
                    "",
                ):
                    continue
                app_name = source if source not in ("custom_tools",) else "external"
                bucket = external_apps.setdefault(
                    app_name,
                    {"app_name": app_name, "tools": [], "tool_count": 0, "categories": set()},
                )
                desc = getattr(tool, "description", "") or ""
                bucket["tools"].append(
                    {
                        "name": tool_name,
                        "category": getattr(tool, "category", "") or "",
                        "description": desc[:100] + ("..." if len(desc) > 100 else ""),
                    }
                )
                bucket["tool_count"] += 1
                if getattr(tool, "category", None):
                    bucket["categories"].add(tool.category)

            for app_data in external_apps.values():
                app_data["categories"] = list(app_data["categories"])

            self.get_tools()
            return {
                "external_apps": list(external_apps.values()),
                "total_external_apps": len(external_apps),
                "total_external_tools": sum(app["tool_count"] for app in external_apps.values()),
                "discovery_stats": self._discovery_stats,
            }
        except Exception as e:
            frappe.logger("custom_tools_plugin").error(f"Failed to get external app summary: {str(e)}")
            return {"external_apps": [], "total_external_apps": 0, "total_external_tools": 0, "error": str(e)}

    def refresh_external_tools(self) -> Dict[str, Any]:
        try:
            from lumen_assistant.core.tool_registry import get_tool_registry

            ok = get_tool_registry().refresh_tools()
            self.get_tools()
            return {
                "success": bool(ok),
                "message": "External tools refreshed" if ok else "Refresh failed",
                "external_tools": len(self._external_tools),
                "discovery_stats": self._discovery_stats,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
