# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Unified JSON-backed store on Lumen Settings and Lumen Chat Settings.

Consolidates plugin configs, tool configs, skills, prompt categories, and prompt
templates into the two single Settings DocTypes so the
app ships only Lumen Settings, Lumen Chat Settings, and Lumen Knowledge (plus
runtime/data DocTypes).
"""

from __future__ import annotations

import json
from typing import Any

import frappe

_CACHE_PREFIX = "lumen_settings_store:"

LUMEN_SETTINGS = "Lumen Settings"
CHAT_SETTINGS = "Lumen Chat Settings"

PLUGINS_FIELD = "plugins_config_json"
TOOLS_FIELD = "tools_config_json"
SKILLS_FIELD = "skills_config_json"
PROMPT_CATEGORIES_FIELD = "prompt_categories_json"
PROMPTS_FIELD = "prompts_config_json"


def _cache_key(doctype: str, field: str) -> str:
    return f"{_CACHE_PREFIX}{doctype}:{field}"


def _read_map(doctype: str, field: str) -> dict[str, dict[str, Any]]:
    key = _cache_key(doctype, field)
    cached = frappe.cache.get_value(key)
    if isinstance(cached, dict):
        return cached

    raw = None
    try:
        raw = frappe.db.get_single_value(doctype, field)
    except Exception:
        raw = None

    data: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        data = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                data = parsed
        except ValueError:
            data = {}

    frappe.cache.set_value(key, data)
    return data


def _write_map(doctype: str, field: str, data: dict[str, dict[str, Any]]) -> None:
    frappe.db.set_single_value(doctype, field, json.dumps(data, default=str), update_modified=False)
    frappe.cache.delete_value(_cache_key(doctype, field))


def invalidate_all() -> None:
    for dt, fld in (
        (LUMEN_SETTINGS, PLUGINS_FIELD),
        (LUMEN_SETTINGS, TOOLS_FIELD),
        (LUMEN_SETTINGS, SKILLS_FIELD),
        (LUMEN_SETTINGS, PROMPT_CATEGORIES_FIELD),
        (LUMEN_SETTINGS, PROMPTS_FIELD),
    ):
        frappe.cache.delete_value(_cache_key(dt, fld))


# ── Plugins ──────────────────────────────────────────────────────────────────


def get_plugins() -> dict[str, dict[str, Any]]:
    return dict(_read_map(LUMEN_SETTINGS, PLUGINS_FIELD))


def get_plugin(plugin_name: str) -> dict[str, Any] | None:
    return _read_map(LUMEN_SETTINGS, PLUGINS_FIELD).get(plugin_name)


def save_plugins(plugins: dict[str, dict[str, Any]]) -> None:
    _write_map(LUMEN_SETTINGS, PLUGINS_FIELD, plugins)


def upsert_plugin(plugin_name: str, data: dict[str, Any]) -> dict[str, Any]:
    plugins = get_plugins()
    existing = dict(plugins.get(plugin_name) or {})
    existing.update(data)
    existing["plugin_name"] = plugin_name
    plugins[plugin_name] = existing
    save_plugins(plugins)
    return existing


def delete_plugin(plugin_name: str) -> bool:
    plugins = get_plugins()
    if plugin_name not in plugins:
        return False
    plugins.pop(plugin_name, None)
    save_plugins(plugins)
    return True


# ── Tools ────────────────────────────────────────────────────────────────────


def get_tools() -> dict[str, dict[str, Any]]:
    return dict(_read_map(LUMEN_SETTINGS, TOOLS_FIELD))


def get_tool(tool_name: str) -> dict[str, Any] | None:
    return _read_map(LUMEN_SETTINGS, TOOLS_FIELD).get(tool_name)


def save_tools(tools: dict[str, dict[str, Any]]) -> None:
    _write_map(LUMEN_SETTINGS, TOOLS_FIELD, tools)


def upsert_tool(tool_name: str, data: dict[str, Any]) -> dict[str, Any]:
    tools = get_tools()
    existing = dict(tools.get(tool_name) or {})
    existing.update(data)
    existing["tool_name"] = tool_name
    tools[tool_name] = existing
    save_tools(tools)
    return existing


def delete_tool(tool_name: str) -> bool:
    tools = get_tools()
    if tool_name not in tools:
        return False
    tools.pop(tool_name, None)
    save_tools(tools)
    return True


# ── Skills ───────────────────────────────────────────────────────────────────


def get_skills() -> dict[str, dict[str, Any]]:
    return dict(_read_map(LUMEN_SETTINGS, SKILLS_FIELD))


def get_skill(key_or_id: str) -> dict[str, Any] | None:
    skills = _read_map(LUMEN_SETTINGS, SKILLS_FIELD)
    if key_or_id in skills:
        return skills[key_or_id]
    for item in skills.values():
        if item.get("skill_id") == key_or_id or item.get("name") == key_or_id:
            return item
    return None


def save_skills(skills: dict[str, dict[str, Any]]) -> None:
    _write_map(LUMEN_SETTINGS, SKILLS_FIELD, skills)


def upsert_skill(skill_id: str, data: dict[str, Any]) -> dict[str, Any]:
    skills = get_skills()
    existing = dict(skills.get(skill_id) or {})
    existing.update(data)
    existing["skill_id"] = skill_id
    existing.setdefault("name", skill_id)
    skills[skill_id] = existing
    save_skills(skills)
    return existing


def delete_skill(skill_id: str) -> bool:
    skills = get_skills()
    target = skill_id if skill_id in skills else next(
        (k for k, v in skills.items() if v.get("name") == skill_id or v.get("skill_id") == skill_id),
        None,
    )
    if not target:
        return False
    skills.pop(target, None)
    save_skills(skills)
    return True


def user_can_access_skill(skill: dict[str, Any], user: str | None = None) -> bool:
    user = user or frappe.session.user
    if user == "Administrator" or "System Manager" in frappe.get_roles(user):
        return True
    if skill.get("owner_user") == user:
        return True
    status = skill.get("status")
    if status != "Published":
        return False
    if skill.get("is_system") or skill.get("visibility") == "Public":
        return True
    if skill.get("visibility") == "Shared":
        user_roles = set(frappe.get_roles(user))
        shared = set(skill.get("shared_with_roles") or [])
        return bool(user_roles & shared)
    return False


# ── Prompt Categories & Templates ────────────────────────────────────────────


def get_prompt_categories() -> dict[str, dict[str, Any]]:
    return dict(_read_map(LUMEN_SETTINGS, PROMPT_CATEGORIES_FIELD))


def save_prompt_categories(cats: dict[str, dict[str, Any]]) -> None:
    _write_map(LUMEN_SETTINGS, PROMPT_CATEGORIES_FIELD, cats)


def upsert_prompt_category(category_id: str, data: dict[str, Any]) -> dict[str, Any]:
    cats = get_prompt_categories()
    existing = dict(cats.get(category_id) or {})
    existing.update(data)
    existing["category_id"] = category_id
    existing.setdefault("name", category_id)
    cats[category_id] = existing
    save_prompt_categories(cats)
    return existing


def get_prompts() -> dict[str, dict[str, Any]]:
    return dict(_read_map(LUMEN_SETTINGS, PROMPTS_FIELD))


def get_prompt(key_or_id: str) -> dict[str, Any] | None:
    prompts = _read_map(LUMEN_SETTINGS, PROMPTS_FIELD)
    if key_or_id in prompts:
        return prompts[key_or_id]
    for item in prompts.values():
        if item.get("prompt_id") == key_or_id or item.get("name") == key_or_id:
            return item
    return None


def save_prompts(prompts: dict[str, dict[str, Any]]) -> None:
    _write_map(LUMEN_SETTINGS, PROMPTS_FIELD, prompts)


def upsert_prompt(prompt_id: str, data: dict[str, Any]) -> dict[str, Any]:
    prompts = get_prompts()
    existing = dict(prompts.get(prompt_id) or {})
    existing.update(data)
    existing["prompt_id"] = prompt_id
    existing.setdefault("name", prompt_id)
    prompts[prompt_id] = existing
    save_prompts(prompts)
    return existing


def delete_prompt(prompt_id: str) -> bool:
    prompts = get_prompts()
    target = prompt_id if prompt_id in prompts else next(
        (k for k, v in prompts.items() if v.get("name") == prompt_id or v.get("prompt_id") == prompt_id),
        None,
    )
    if not target:
        return False
    prompts.pop(target, None)
    save_prompts(prompts)
    return True


def user_can_access_prompt(prompt: dict[str, Any], user: str | None = None) -> bool:
    user = user or frappe.session.user
    if user == "Administrator" or "System Manager" in frappe.get_roles(user):
        return True
    if prompt.get("owner_user") == user:
        return True
    if prompt.get("status") != "Published":
        return False
    if prompt.get("is_system") or prompt.get("visibility") == "Public":
        return True
    if prompt.get("visibility") == "Shared":
        user_roles = set(frappe.get_roles(user))
        shared = set(prompt.get("shared_with_roles") or [])
        return bool(user_roles & shared)
    return False
