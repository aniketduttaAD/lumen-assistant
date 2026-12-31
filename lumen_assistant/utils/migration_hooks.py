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
Migration hooks for tool cache management.

This module provides hooks that integrate with Frappe's migration system
to automatically refresh tool discovery cache when needed.
"""

from typing import Any

import frappe
from frappe import _


def after_migrate():
    """
    Hook called after bench migrate completes.

    This ensures tool cache is refreshed with any new tools
    that may have been added during migration, and installs/updates
    system prompt categories and templates.
    """
    try:
        from lumen_assistant.chat.engine.app_knowledge import ensure_fulltext_index

        ensure_fulltext_index()
    except Exception as e:
        frappe.logger("migration_hooks").warning(f"FULLTEXT ensure: {e}")

    try:
        frappe.logger("migration_hooks").info("Starting post-migration tool cache refresh")

        # Import here to avoid circular imports
        from lumen_assistant.utils.tool_cache import refresh_tool_cache

        # Force refresh to ensure all changes are picked up
        result = refresh_tool_cache(force=True)

        if result.get("success"):
            stats = result.get("stats", {})
            tools_count = stats.get("cached_tools_count", 0)

            frappe.logger("migration_hooks").info(
                f"Successfully refreshed tool cache: {tools_count} tools discovered"
            )
        else:
            error = result.get("error", "Unknown error")
            frappe.logger("migration_hooks").warning(f"Tool cache refresh had issues: {error}")

    except Exception as e:
        # Don't fail migration due to cache issues
        frappe.logger("migration_hooks").error(f"Failed to refresh tool cache after migration: {str(e)}")

    # Install/update system prompt categories (must run before templates)
    _install_system_prompt_categories()

    # Install/update system prompt templates
    _install_system_prompt_templates()

    # Install/update system skills
    _install_system_skills()

    # Install/update skills from other apps
    _install_app_skills()

    # Sync plugin configurations from discovered plugins
    _sync_plugin_configurations()

    # Sync tool configurations from discovered plugins
    _sync_tool_configurations()


def before_migrate():
    """
    Hook called before bench migrate starts.

    This clears tool cache to ensure clean state for migration.
    """
    try:
        frappe.logger("migration_hooks").info("Clearing tool cache before migration")

        from lumen_assistant.utils.tool_cache import get_tool_cache

        cache = get_tool_cache()
        cache.invalidate_cache()

        frappe.logger("migration_hooks").info("Tool cache cleared successfully")

    except Exception as e:
        # Don't fail migration due to cache issues
        frappe.logger("migration_hooks").warning(f"Failed to clear tool cache before migration: {str(e)}")


def after_install():
    """
    Hook called after app installation.

    Initializes tool discovery, cache, and system prompt templates.
    """
    try:
        frappe.logger("migration_hooks").info("Initializing tool discovery after app install")

        from lumen_assistant.core.tool_registry import get_tool_registry
        from lumen_assistant.utils.plugin_manager import get_plugin_manager

        plugin_manager = get_plugin_manager()
        plugin_manager.refresh_plugins()
        registry = get_tool_registry()
        registry.refresh_tools()
        tools_discovered = len(plugin_manager.get_all_tools())
        frappe.logger("migration_hooks").info(
            f"Tool discovery initialized: {tools_discovered} tools found"
        )

    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to initialize tool discovery: {str(e)}")

    # Install system prompt categories (must run before templates)
    _install_system_prompt_categories()

    # Install system prompt templates
    _install_system_prompt_templates()

    # Install system skills
    _install_system_skills()

    # Install skills from other apps
    _install_app_skills()

    # Offer the migration plugin on a fresh install;
    # before the sync, which would otherwise seed its row switched off
    _enable_migration_plugin()

    # Sync plugin configurations from discovered plugins
    _sync_plugin_configurations()

    # Sync tool configurations from discovered plugins
    _sync_tool_configurations()

    # Code execution and raw SQL start switched off; an administrator turns them on
    _disable_risky_tools()

    # Set default values for Lumen Settings
    _set_settings_defaults()


def after_uninstall():
    """
    Hook called after app uninstallation.

    Cleans up:
    1. Custom fields added to core doctypes
    2. Tool cache entries from this app
    """
    try:
        frappe.logger("migration_hooks").info("Starting cleanup after app uninstall")

        # Remove custom field from User doctype
        if frappe.db.exists("Custom Field", {"dt": "User", "fieldname": "lumen_enabled"}):
            frappe.delete_doc("Custom Field", "User-lumen_enabled", force=True, ignore_permissions=True)
            frappe.db.commit()
            frappe.logger("migration_hooks").info("Removed lumen_enabled custom field from User doctype")

        # Clean up tool cache
        from lumen_assistant.utils.tool_cache import get_tool_cache

        cache = get_tool_cache()
        cache.invalidate_cache()

        frappe.logger("migration_hooks").info("Cleanup completed after app uninstall")

    except Exception as e:
        frappe.logger("migration_hooks").warning(f"Failed to complete cleanup: {str(e)}")


def on_app_install(app_name: str):
    """
    Hook called when any app is installed.

    Args:
        app_name: Name of the installed app
    """
    try:
        frappe.logger("migration_hooks").info(f"App {app_name} installed, refreshing tool cache")

        from lumen_assistant.utils.tool_cache import refresh_tool_cache

        # Refresh cache to pick up any new tools from the installed app
        result = refresh_tool_cache(force=True)

        if result.get("success"):
            frappe.logger("migration_hooks").info(f"Tool cache refreshed after {app_name} installation")
        else:
            frappe.logger("migration_hooks").warning(
                f"Tool cache refresh after {app_name} installation had issues"
            )

    except Exception as e:
        frappe.logger("migration_hooks").warning(
            f"Failed to refresh tool cache after {app_name} installation: {str(e)}"
        )


def on_app_uninstall(app_name: str):
    """
    Hook called when any app is uninstalled.

    Args:
        app_name: Name of the uninstalled app
    """
    try:
        frappe.logger("migration_hooks").info(f"App {app_name} uninstalled, refreshing tool cache")

        from lumen_assistant.utils.tool_cache import refresh_tool_cache

        # Refresh cache to remove tools from the uninstalled app
        result = refresh_tool_cache(force=True)

        if result.get("success"):
            frappe.logger("migration_hooks").info(f"Tool cache refreshed after {app_name} uninstallation")
        else:
            frappe.logger("migration_hooks").warning(
                f"Tool cache refresh after {app_name} uninstallation had issues"
            )

    except Exception as e:
        frappe.logger("migration_hooks").warning(
            f"Failed to refresh tool cache after {app_name} uninstallation: {str(e)}"
        )


def before_app_uninstall(app_name: str):
    """Remove Lumen skills registered by an uninstalled app from Lumen Settings."""
    if app_name == "lumen_assistant":
        return

    try:
        from lumen_assistant.utils import settings_store

        skills = settings_store.get_skills()
        removed = 0
        for sid, s in list(skills.items()):
            if s.get("source_app") == app_name and s.get("is_system"):
                skills.pop(sid, None)
                removed += 1
        if removed:
            settings_store.save_skills(skills)
            frappe.db.commit()
            frappe.logger("migration_hooks").info(
                f"Removed {removed} skill(s) registered by uninstalled app '{app_name}'"
            )

        # Also prune tool config rows belonging to the uninstalled external app
        tools = settings_store.get_tools()
        tools_removed = 0
        for tname, tcfg in list(tools.items()):
            if isinstance(tcfg, dict) and tcfg.get("source_app") == app_name:
                tools.pop(tname, None)
                tools_removed += 1
        if tools_removed:
            settings_store.save_tools(tools)
            frappe.db.commit()
            frappe.logger("migration_hooks").info(
                f"Removed {tools_removed} tool config(s) registered by uninstalled app '{app_name}'"
            )
    except Exception as e:
        frappe.logger("migration_hooks").warning(
            f"Failed to clean up skills for uninstalled app '{app_name}': {str(e)}"
        )


def get_migration_status() -> dict[str, Any]:
    """
    Get status of migration-related tool cache operations.

    Returns:
        Status dictionary with cache and discovery information
    """
    try:
        from lumen_assistant.core.tool_registry import get_tool_registry
        from lumen_assistant.utils.tool_cache import get_tool_cache

        cache = get_tool_cache()
        registry = get_tool_registry()

        return {
            "cache_stats": cache.get_cache_stats(),
            "registry_stats": registry.get_stats(),
            "migration_hooks_active": True,
        }

    except Exception as e:
        return {"error": str(e), "migration_hooks_active": False}


def _install_system_prompt_categories():
    """Install system prompt categories from data file into Lumen Settings."""
    import json
    import os

    try:
        from lumen_assistant.utils import settings_store

        data_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "data", "system_prompt_categories.json"
        )
        if not os.path.exists(data_path):
            return

        # nosemgrep: frappe-security-file-traversal — app-bundled seed JSON, path derived from __file__
        with open(data_path) as f:
            categories = json.load(f)

        stored = settings_store.get_prompt_categories()
        for cat_data in categories:
            cid = cat_data.get("category_id")
            if not cid:
                continue
            stored[cid] = {
                "name": cid,
                "category_id": cid,
                "category_name": cat_data.get("category_name"),
                "description": cat_data.get("description"),
                "icon": cat_data.get("icon"),
                "color": cat_data.get("color"),
                "is_group": cat_data.get("is_group", 0),
                "parent_prompt_category": cat_data.get("parent_prompt_category"),
            }
        settings_store.save_prompt_categories(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to install system prompt categories: {str(e)}")


def _install_system_prompt_templates():
    """Install system prompt templates from fixtures into Lumen Settings."""
    import json
    import os

    try:
        from lumen_assistant.utils import settings_store

        data_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "data", "system_prompt_templates.json"
        )
        if not os.path.exists(data_path):
            return

        # nosemgrep: frappe-security-file-traversal — app-bundled seed JSON, path derived from __file__
        with open(data_path) as f:
            templates = json.load(f)

        valid_prompt_ids = {t.get("prompt_id") for t in templates}
        stored = settings_store.get_prompts()

        for pid in [k for k, v in stored.items() if v.get("is_system") and k not in valid_prompt_ids]:
            stored.pop(pid, None)

        for template_data in templates:
            pid = template_data.get("prompt_id")
            if not pid:
                continue
            existing = dict(stored.get(pid) or {})
            stored[pid] = {
                **existing,
                "name": pid,
                "prompt_id": pid,
                "title": template_data.get("title"),
                "description": template_data.get("description"),
                "status": template_data.get("status", "Published"),
                "visibility": template_data.get("visibility", "Public"),
                "is_system": 1,
                "rendering_engine": template_data.get("rendering_engine", "Jinja2"),
                "template_content": template_data.get("template_content"),
                "owner_user": existing.get("owner_user") or "Administrator",
                "category": template_data.get("category"),
                "arguments": template_data.get("arguments", []),
            }

        settings_store.save_prompts(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to install system prompt templates: {str(e)}")


def _install_system_skills():
    """Install system skills from manifest into Lumen Settings."""
    import json
    import os

    try:
        from lumen_assistant.utils import settings_store

        app_dir = os.path.dirname(os.path.dirname(__file__))
        data_path = os.path.join(app_dir, "data", "system_skills.json")
        if not os.path.exists(data_path):
            return

        # nosemgrep: frappe-security-file-traversal — app-bundled skills manifest, path derived from __file__
        with open(data_path) as f:
            skills_manifest = json.load(f)

        docs_skills_dir = os.path.join(app_dir, "docs", "skills")
        valid_skill_ids = {s.get("skill_id") for s in skills_manifest}
        stored = settings_store.get_skills()

        for sid in [
            k
            for k, v in stored.items()
            if v.get("is_system") and v.get("source_app") in (None, "", "lumen_assistant") and k not in valid_skill_ids
        ]:
            stored.pop(sid, None)

        for skill_data in skills_manifest:
            skill_id = skill_data.get("skill_id")
            if not skill_id:
                continue
            content_file = skill_data.get("content_file")
            content = ""
            if content_file:
                content_path = os.path.join(docs_skills_dir, content_file)
                if os.path.exists(content_path):
                    # nosemgrep: frappe-security-file-traversal — skill markdown under app docs dir, filename from app-controlled manifest
                    with open(content_path) as f:
                        content = f.read()
                else:
                    continue

            existing = dict(stored.get(skill_id) or {})
            stored[skill_id] = {
                **existing,
                "name": skill_id,
                "skill_id": skill_id,
                "title": skill_data.get("title"),
                "description": skill_data.get("description"),
                "status": skill_data.get("status", "Published"),
                "visibility": skill_data.get("visibility", "Public"),
                "is_system": 1,
                "skill_type": skill_data.get("skill_type", "Tool Usage"),
                "linked_tool": skill_data.get("linked_tool"),
                "content": content or existing.get("content", ""),
                "owner_user": existing.get("owner_user") or "Administrator",
                "category": skill_data.get("category"),
                "source_app": "lumen_assistant",
                "requires_app": skill_data.get("requires_app"),
                "risk": skill_data.get("risk"),
                "governs": skill_data.get("governs"),
                "disabled": existing.get("disabled") or skill_data.get("disabled") or 0,
            }
            # Callers: after_migrate. Reads system_skills.json.

        settings_store.save_skills(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to install system skills: {str(e)}")


def _install_app_skills():
    """Install skills from other apps via the ``assistant_skills`` hook into Lumen Settings."""
    import json
    import os

    try:
        from lumen_assistant.utils import settings_store

        hook_entries = frappe.get_hooks("assistant_skills") or []
        if not hook_entries:
            return

        stored = settings_store.get_skills()

        for entry in hook_entries:
            app_name = entry.get("app")
            manifest_rel = entry.get("manifest")
            content_dir_rel = entry.get("content_dir")
            if not app_name or not manifest_rel:
                continue
            try:
                app_path = frappe.get_app_path(app_name)
            except Exception:
                continue

            manifest_path = os.path.join(app_path, manifest_rel)
            content_dir = os.path.join(app_path, content_dir_rel) if content_dir_rel else None
            if not os.path.exists(manifest_path):
                continue

            # nosemgrep: frappe-security-file-traversal — manifest path from frappe.get_app_path, not user input
            with open(manifest_path) as f:
                skills_manifest = json.load(f)

            valid_ids = {s.get("skill_id") for s in skills_manifest}
            for sid in [
                k for k, v in stored.items() if v.get("is_system") and v.get("source_app") == app_name and k not in valid_ids
            ]:
                stored.pop(sid, None)

            for skill_data in skills_manifest:
                skill_id = skill_data.get("skill_id")
                if not skill_id:
                    continue
                content = ""
                content_file = skill_data.get("content_file")
                if content_file and content_dir:
                    content_path = os.path.join(content_dir, content_file)
                    if os.path.exists(content_path):
                        # nosemgrep: frappe-security-file-traversal — skill markdown under app-controlled content_dir, filename from app-controlled manifest
                        with open(content_path) as f:
                            content = f.read()
                    else:
                        continue

                existing = dict(stored.get(skill_id) or {})
                stored[skill_id] = {
                    **existing,
                    "name": skill_id,
                    "skill_id": skill_id,
                    "title": skill_data.get("title"),
                    "description": skill_data.get("description"),
                    "status": skill_data.get("status", "Published"),
                    "visibility": skill_data.get("visibility", "Public"),
                    "is_system": 1,
                    "skill_type": skill_data.get("skill_type", "Workflow"),
                    "linked_tool": skill_data.get("linked_tool"),
                    "category": skill_data.get("category"),
                    "risk": skill_data.get("risk"),
                    "governs": skill_data.get("governs"),
                    "disabled": int(skill_data.get("disabled", 0)),
                    "content": content or existing.get("content", ""),
                    "owner_user": existing.get("owner_user") or "Administrator",
                    "source_app": app_name,
                    "requires_app": skill_data.get("requires_app"),
                }

        settings_store.save_skills(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to install app skills: {str(e)}")


def _enable_migration_plugin():
    """Ensure the migration plugin is on for a fresh install (tools used to live in core)."""
    try:
        import json

        from lumen_assistant.utils import settings_store

        plugins = settings_store.get_plugins()
        if "migration" not in plugins or not plugins["migration"].get("enabled"):
            row = plugins.get("migration") or {}
            row.update(
                {
                    "plugin_name": "migration",
                    "display_name": row.get("display_name") or "Migration",
                    "enabled": 1,
                    "discovered_at": row.get("discovered_at") or frappe.utils.now(),
                }
            )
            plugins["migration"] = row
            settings_store.save_plugins(plugins)

    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to enable the migration plugin: {str(e)}")


def _sync_plugin_configurations():
    """Sync plugin configurations from discovered plugins into Lumen Settings."""
    try:
        from lumen_assistant.utils import settings_store
        from lumen_assistant.utils.plugin_manager import PluginDiscovery, read_legacy_enabled_plugins

        discovery = PluginDiscovery()
        discovered_plugins = discovery.discover_plugins()
        discovered_plugin_names = set(discovered_plugins.keys())
        legacy_enabled = read_legacy_enabled_plugins()

        stored = settings_store.get_plugins()
        now_ts = frappe.utils.now()

        for plugin_name, plugin_info in discovered_plugins.items():
            if plugin_name not in stored:
                stored[plugin_name] = {
                    "plugin_name": plugin_name,
                    "display_name": plugin_info.display_name,
                    "description": plugin_info.description,
                    "enabled": 1 if plugin_name in legacy_enabled else 0,
                    "discovered_at": now_ts,
                }

        for name in list(stored.keys()):
            if name not in discovered_plugin_names:
                stored.pop(name, None)

        settings_store.save_plugins(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to sync plugin configurations: {str(e)}")


def _set_settings_defaults():
    """Set default values for Lumen Settings on fresh install.

    Reads defaults from DocField metadata and applies them, matching
    ERPNext's pattern. For existing sites, use migration patches instead.
    """
    default_values = frappe.db.sql(
        """SELECT fieldname, `default` FROM `tabDocField`
        WHERE parent=%s AND `default` IS NOT NULL AND `default` != ''""",
        "Lumen Settings",
    )
    if default_values:
        try:
            doc = frappe.get_doc("Lumen Settings")
            for fieldname, value in default_values:
                doc.set(fieldname, value)
            doc.flags.ignore_mandatory = True
            doc.save(ignore_permissions=True)
            frappe.logger("migration_hooks").info("Set default values for Lumen Settings")
        except frappe.ValidationError:
            pass


def _sync_tool_configurations():
    """Sync tool configurations from discovered plugins into Lumen Settings."""
    try:
        from lumen_assistant.utils import settings_store
        from lumen_assistant.utils.plugin_manager import get_plugin_manager
        from lumen_assistant.utils.tool_category_detector import detect_tool_category

        plugin_manager = get_plugin_manager()
        all_tools = plugin_manager.get_all_tools()
        external_tools = _get_external_tools_for_sync()
        discovered_tool_names = set(all_tools.keys()) | set(external_tools.keys())

        stored = settings_store.get_tools()

        for tool_name, tool_info in all_tools.items():
            if tool_name in stored:
                continue
            try:
                category = detect_tool_category(tool_info.instance)
            except Exception:
                category = "read_write"
            stored[tool_name] = {
                "tool_name": tool_name,
                "plugin_name": tool_info.plugin_name,
                "description": tool_info.description or "",
                "enabled": 1,
                "tool_category": category,
                "auto_detected_category": category,
                "category_override": 0,
                "role_access_mode": "Allow All",
                "role_access": [],
                "user_access": [],
                "source_app": getattr(tool_info.instance, "source_app", "lumen_assistant"),
                "module_path": f"{tool_info.instance.__class__.__module__}.{tool_info.instance.__class__.__name__}",
            }

        for tool_name, tool_data in external_tools.items():
            if tool_name in stored:
                continue
            stored[tool_name] = {
                "tool_name": tool_name,
                "plugin_name": "custom_tools",
                "description": tool_data.get("description", ""),
                "enabled": 1,
                "tool_category": "read_write",
                "auto_detected_category": "read_write",
                "category_override": 0,
                "role_access_mode": "Allow All",
                "role_access": [],
                "user_access": [],
                "source_app": tool_data.get("source_app", "external"),
                "module_path": tool_data.get("module_path", ""),
            }

        for name in list(stored.keys()):
            if name not in discovered_tool_names:
                stored.pop(name, None)

        settings_store.save_tools(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to sync tool configurations: {str(e)}")
        frappe.logger("migration_hooks").error(f"Failed to sync tool configurations: {str(e)}")


# Tools a new install has switched off. Existing sites keep what they have.
OFF_BY_DEFAULT_TOOLS = ("run_python_code", "run_database_query")


def _disable_risky_tools():
    """Switch off code execution and raw SQL after the first tool sync of a fresh install."""
    try:
        from lumen_assistant.utils import settings_store

        stored = settings_store.get_tools()
        for name in OFF_BY_DEFAULT_TOOLS:
            if name in stored:
                stored[name]["enabled"] = 0
        settings_store.save_tools(stored)
        frappe.db.commit()
    except Exception as e:
        frappe.logger("migration_hooks").error(f"Failed to switch off risky tools: {str(e)}")


def _get_external_tools_for_sync() -> dict:
    """Get external tools from hooks for sync."""
    external_tools = {}

    try:
        assistant_tools_hooks = frappe.get_hooks("assistant_tools") or []
        for tool_path in assistant_tools_hooks:
            try:
                parts = tool_path.rsplit(".", 1)
                if len(parts) == 2:
                    module_path, class_name = parts
                    module = __import__(module_path, fromlist=[class_name])
                    tool_class = getattr(module, class_name)
                    tool_instance = tool_class()
                    tool_name = getattr(tool_instance, "name", parts[0].split(".")[-1])

                    external_tools[tool_name] = {
                        "name": tool_name,
                        "description": getattr(tool_instance, "description", "External tool"),
                        "source_app": getattr(tool_instance, "source_app", parts[0].split(".")[0]),
                        "module_path": tool_path,
                    }
            except Exception as e:
                frappe.logger("migration_hooks").warning(f"Failed to load external tool {tool_path}: {e}")
    except Exception as e:
        frappe.logger("migration_hooks").warning(f"Failed to get external tools: {e}")

    return external_tools


# Export functions for hooks registration
__all__ = [
    "after_migrate",
    "before_migrate",
    "after_install",
    "after_uninstall",
    "on_app_install",
    "on_app_uninstall",
    "get_migration_status",
    "_sync_plugin_configurations",
    "_sync_tool_configurations",
]
