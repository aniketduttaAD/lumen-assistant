# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Client API and Jinja names read from the installed code (plan §5.5), so the assistant checks a
name instead of trusting its memory. Cached per installed app versions."""

import hashlib
import os
import re

import frappe

from lumen_assistant.chat.engine.app_knowledge.indexer import (
    app_root,
    app_version,
    iter_files,
    public_js_names,
)

CACHE_TTL = 24 * 3600
FORM_JS = ("frappe", "public", "js", "frappe", "form", "form.js")
CLASS_METHOD = re.compile(r"^\s{1,8}(?:async\s+|static\s+)?([a-z_]\w*)\s*\([^)]*\)\s*\{", re.M)
NOT_METHODS = {"if", "for", "while", "switch", "catch", "function", "return", "constructor"}
TRIGGER = re.compile(r"\.trigger\(\s*[\"'](\w+)[\"']")
# Properties of a form object that scripts read; set in the constructor, so no method matches them.
FRM_PROPERTIES = (
    "doc",
    "doctype",
    "docname",
    "fields_dict",
    "meta",
    "page",
    "wrapper",
    "layout",
    "toolbar",
    "dashboard",
    "timeline",
    "sidebar",
    "custom_buttons",
    "perm",
    "is_new",
    "script_manager",
    "states",
    "attachments",
    "assign_to",
    "events",
)
# Form events the script manager fires on a form; trigger() calls in form JS add the rest.
STANDARD_EVENTS = (
    "setup",
    "onload",
    "refresh",
    "onload_post_render",
    "validate",
    "before_save",
    "after_save",
    "before_submit",
    "on_submit",
    "before_cancel",
    "after_cancel",
    "before_discard",
    "after_discard",
    "timeline_refresh",
    "before_workflow_action",
    "after_workflow_action",
)


def _versions_key() -> str:
    parts = []
    for app in frappe.get_installed_apps():
        try:
            parts.append(f"{app}@{app_version(app, app_root(app))}")
        except Exception:
            parts.append(app)
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _form_methods(text: str) -> list[str]:
    start = text.find("class FrappeForm")
    body = text[start:] if start >= 0 else text
    return sorted({m for m in CLASS_METHOD.findall(body) if m not in NOT_METHODS and not m.startswith("_")})


def build_client_api() -> dict:
    """frm methods, form events and every app's public JS names."""
    form_js = _read(os.path.join(app_root("frappe"), *FORM_JS))
    form_dir = os.path.join(app_root("frappe"), "frappe", "public", "js", "frappe", "form")
    events = set(STANDARD_EVENTS)
    for name in os.listdir(form_dir) if os.path.isdir(form_dir) else []:
        if name.endswith(".js"):
            events.update(TRIGGER.findall(_read(os.path.join(form_dir, name))))
    names: dict[str, list[str]] = {}
    for app in frappe.get_installed_apps():
        root = app_root(app)
        found = set()
        for rel, full in iter_files(root):
            if rel.endswith(".js") and "/public/" in f"/{rel}":
                found.update(public_js_names(_read(full)))
        names[app] = sorted(found)
    return {
        "frm_methods": _form_methods(form_js),
        "frm_properties": list(FRM_PROPERTIES),
        "form_events": sorted(events),
        "names_by_app": names,
    }


def client_api() -> dict:
    key = f"lumen_client_api:{_versions_key()}"
    cached = frappe.cache.get_value(key)
    if cached:
        return cached
    data = build_client_api()
    frappe.cache.set_value(key, data, expires_in_sec=CACHE_TTL)
    return data


def known_client_names() -> set:
    """Every dotted name scripts may call: frappe.* functions and app namespaces."""
    data = client_api()
    return {n for names in data["names_by_app"].values() for n in names}


def _walk(node, prefix: str, depth: int, out: set, seen: set):
    if depth > 4 or id(node) in seen:
        return
    seen = seen | {id(node)}
    for key in list(node.keys()) if isinstance(node, dict) else []:
        if not isinstance(key, str) or (key.startswith("_") and key not in ("_", "_dict")):
            continue
        name = f"{prefix}.{key}" if prefix else key
        out.add(name)
        value = node[key]
        if isinstance(value, dict) and value:
            _walk(value, name, depth + 1, out, seen)


def jinja_names() -> dict:
    """Globals (dotted, from Frappe and every app's `jinja` hook) and filters of frappe.get_jenv()."""
    key = f"lumen_jinja_names:{_versions_key()}"
    cached = frappe.cache.get_value(key)
    if cached:
        return cached
    env = frappe.get_jenv()
    globals_ = set()
    _walk(dict(env.globals), "", 0, globals_, set())
    data = {"globals": sorted(globals_), "filters": sorted(env.filters)}
    frappe.cache.set_value(key, data, expires_in_sec=CACHE_TTL)
    return data
