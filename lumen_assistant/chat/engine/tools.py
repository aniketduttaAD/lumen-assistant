# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The engine's view of Lumen tools: the registry in-process, never the MCP endpoint.

Permission checks and audit stay in ``ToolRegistry.execute_tool``. This module adds what a model
needs on top: Gemini-safe schemas, load-as-needed (``find_tools``), skills (``load_skill``),
memories (``save_memory``), approval rules, and fencing of results as untrusted data.
"""

from __future__ import annotations

import copy
import json

import frappe
from frappe import _

from lumen_assistant.chat.approval_policy import approval_reason  # noqa: F401  (re-exported)
from lumen_assistant.chat.engine import constants

FIND_TOOLS = "find_tools"
LOAD_SKILL = "load_skill"
SAVE_MEMORY = "save_memory"
READ_FILE = "read_file"
VIEW_FILE = "view_file"
META_TOOLS = (FIND_TOOLS, LOAD_SKILL, SAVE_MEMORY, READ_FILE, VIEW_FILE)

# Keywords Gemini's function-declaration schema does not take.
_DROP_KEYS = {"$schema", "$id", "$comment", "examples", "default", "readOnly", "writeOnly", "deprecated"}


def sanitize_schema(schema: dict | None) -> dict:
    """A tool's JSON schema in the subset Gemini accepts: ``$ref`` inlined, unsupported keys gone,
    ``anyOf`` with ``null`` turned into ``nullable``."""
    if not isinstance(schema, dict) or not schema:
        return {"type": "object", "properties": {}}
    defs = {**schema.get("definitions", {}), **schema.get("$defs", {})}

    def walk(node, depth=0):
        if depth > 20:
            return {}
        if isinstance(node, list):
            return [walk(n, depth + 1) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            target = defs.get(node["$ref"].rsplit("/", 1)[-1], {})
            return walk(copy.deepcopy(target), depth + 1)
        out = {}
        for key, value in node.items():
            if key in _DROP_KEYS or key in ("definitions", "$defs"):
                continue
            if key in ("anyOf", "oneOf") and isinstance(value, list):
                options = [v for v in value if not (isinstance(v, dict) and v.get("type") == "null")]
                if len(options) < len(value):
                    out["nullable"] = True
                if len(options) == 1:
                    out.update(walk(options[0], depth + 1))
                    continue
                out["anyOf"] = walk(options, depth + 1)
                continue
            if key == "type" and isinstance(value, list):
                types = [t for t in value if t != "null"]
                if len(types) < len(value):
                    out["nullable"] = True
                out["type"] = types[0] if len(types) == 1 else types
                continue
            if key == "description" and isinstance(value, str) and depth > 0:
                out[key] = value[:120]
                continue
            out[key] = walk(value, depth + 1) if key != "enum" else [str(v) for v in value]
        return out

    clean = walk(schema)
    clean.setdefault("type", "object")
    if clean["type"] == "object":
        clean.setdefault("properties", {})
    return clean


def _registry():
    from lumen_assistant.core.tool_registry import get_tool_registry

    return get_tool_registry()


def available_tools(user: str) -> dict:
    """name -> BaseTool the user may use (plugin, tool-config, role and Frappe permission checks)."""
    return _registry().get_available_tool_instances(user=user)


def declaration(tool) -> dict:
    return {
        "name": tool.name,
        "description": (tool.description or "")[:250],
        "parameters": sanitize_schema(tool.inputSchema),
    }


def meta_declarations(*, include_files: bool = True) -> list[dict]:
    decls = [
        {
            "name": FIND_TOOLS,
            "description": "Search the tools available on this site by what you need to do and load the "
            "matching ones for the rest of this turn. Call it before saying a tool does not exist.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What you need to do, in a few words."}
                },
                "required": ["query"],
            },
        },
        {
            "name": LOAD_SKILL,
            "description": "Read the full text of a skill listed in the skills index before doing that kind of work.",
            "parameters": {
                "type": "object",
                "properties": {"skill_id": {"type": "string"}},
                "required": ["skill_id"],
            },
        },
        {
            "name": SAVE_MEMORY,
            "description": "Remember a fact or lasting preference for this user across chats. Use only when the "
            "user asks you to remember something or states a lasting preference.",
            "parameters": {
                "type": "object",
                "properties": {"content": {"type": "string"}},
                "required": ["content"],
            },
        },
    ]
    if include_files:
        decls.extend(
            [
                {
                    "name": READ_FILE,
                    "description": "Read part of a file the user attached or can read, by File ID: a page range "
                    "of a PDF or picture (from_page), or a line or row range of a sheet, text or Word file (from_row).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_id": {"type": "string"},
                            "from_page": {"type": "integer"},
                            "from_row": {"type": "integer"},
                            "count": {"type": "integer", "description": "Pages (up to 20) or rows (up to 500)."},
                        },
                        "required": ["file_id"],
                    },
                },
                {
                    "name": VIEW_FILE,
                    "description": "Look at a picture, or one page of a PDF, again. Use it when layout, colours, "
                    "handwriting or anything the text does not carry matters.",
                    "parameters": {
                        "type": "object",
                        "properties": {"file_id": {"type": "string"}, "page": {"type": "integer"}},
                        "required": ["file_id"],
                    },
                },
            ]
        )
    return decls


def pinned_tools(user: str) -> list[str]:
    return [name for name, pref in tool_preferences(user).items() if pref == "always_allow"]


_HOWTO_HINTS = (
    "how to",
    "how do i",
    "how do we",
    "how can i",
    "where is",
    "where do i",
    "which button",
    "which tab",
    "why does",
    "does it",
    "can we",
    "configure",
    "setup",
    "set up",
    "enable",
    "workflow",
    "button",
    "custom app",
    "what does",
    "installed app",
    "app do",
)
_REPORT_HINTS = (
    "report",
    "chart",
    "graph",
    "trend",
    "analytics",
    "export",
    "excel",
    "statement",
    "ledger",
    "aging",
    "balance sheet",
    "profit and loss",
    "p&l",
    "trial balance",
)


def _message_intent_flags(message: str | None) -> tuple[bool, bool]:
    text = f" {(message or '').lower()} "
    if not text.strip():
        return False, False
    return any(h in text for h in _HOWTO_HINTS), any(h in text for h in _REPORT_HINTS)


def _intent_tools(message: str | None) -> tuple[str, ...] | None:
    """Pick a 3-4 tool starter set matching the user's message intent."""
    howto, report = _message_intent_flags(message)
    if howto:
        return constants.CORE_TOOLS_HOWTO
    if report:
        return constants.CORE_TOOLS_REPORT
    if f" {(message or '').lower()} ".strip():
        return constants.CORE_TOOLS_DATA
    return None


def _light_core_tools(message: str | None) -> tuple[str, ...]:
    """Fast-tier starter set, with howto/report tools when the message matches."""
    extras: list[str] = []
    howto, report = _message_intent_flags(message)
    if howto:
        extras.extend(constants.CORE_TOOLS_LIGHT_HOWTO)
    if report:
        extras.extend(constants.CORE_TOOLS_LIGHT_REPORT)
    return tuple(dict.fromkeys([*constants.CORE_TOOLS_LIGHT, *extras]))


def initial_tool_names(
    user: str, tools: dict, *, tier: str | None = None, message: str | None = None
) -> list[str]:
    """Tools sent on the turn's first call: all of them, or a tiered/intent set when loading as needed.

    ``tier`` is the auto-router band (``policy.FAST`` / ``WORK`` / ``DEEP``). FAST turns get
    ``CORE_TOOLS_LIGHT``; WORK/DEEP turns with ``lean_core_tools`` use intent preloading when
    ``message`` is given (or ``CORE_TOOLS_LEAN`` otherwise).
    """
    from lumen_assistant.chat.engine.tokens import policy
    from lumen_assistant.chat.tool_loading import load_tools_as_needed

    lean = policy.lean_core_tools()
    work_set = (_intent_tools(message) or constants.CORE_TOOLS_LEAN) if lean else constants.CORE_TOOLS_WORK
    if not load_tools_as_needed(user):
        wanted = [*work_set, *pinned_tools(user), *tools]
        return [n for n in dict.fromkeys(wanted) if n in tools][: constants.MAX_INITIAL_TOOLS]
    core = _light_core_tools(message) if tier == policy.FAST else work_set
    wanted = [*core, *pinned_tools(user)]
    return [name for name in dict.fromkeys(wanted) if name in tools]


_ERP_SYNONYMS: dict[str, tuple[str, ...]] = {
    "post": ("submit", "submitted", "document", "action"),
    "submit": ("post", "posted", "document", "action"),
    "amend": ("cancel", "amended", "document", "action"),
    "cancel": ("amend", "cancelled", "document", "action"),
    "outstanding": ("overdue", "pending", "receivable", "payable", "due"),
    "overdue": ("outstanding", "aging", "due", "pending"),
    "approve": ("approval", "workflow", "pending", "approvals"),
    "approval": ("approve", "workflow", "pending", "approvals"),
    "invoice": ("billing", "sales", "purchase", "receivable", "payable"),
    "payment": ("pay", "paid", "receipt", "entry"),
    "stock": ("inventory", "item", "warehouse", "balance"),
    "inventory": ("stock", "item", "warehouse", "balance"),
    "report": ("analytics", "chart", "export", "ledger"),
    "export": ("excel", "download", "report", "spreadsheet"),
}


def _expanded_query_words(query: str) -> set[str]:
    words = {w for w in (query or "").lower().replace("_", " ").split() if len(w) > 2}
    expanded = set(words)
    for word in words:
        for alias in _ERP_SYNONYMS.get(word, ()):
            if len(alias) > 2:
                expanded.add(alias)
    return expanded


def _pack_tool_boosts(words: set[str]) -> dict[str, int]:
    boosts: dict[str, int] = {}
    try:
        from lumen_assistant.utils.plugin_manager import get_plugin_manager

        packs = get_plugin_manager().get_tool_packs()
    except Exception:
        return boosts
    for pack in packs:
        pack_text = f"{pack.id} {pack.title} {pack.description}".lower().replace("_", " ")
        hits = sum(1 for w in words if w in pack_text)
        if not hits:
            continue
        bonus = 4 * hits
        for tool_name in pack.tools:
            boosts[tool_name] = boosts.get(tool_name, 0) + bonus
    return boosts


def find_tools(query: str, tools: dict, loaded: list[str], limit: int = 5) -> list[str]:
    """Rank the user's tools by word overlap with ``query``; returns names newly loaded."""
    words = _expanded_query_words(query)
    pack_boosts = _pack_tool_boosts(words)
    scored = []
    loaded_set = set(loaded)
    for name, tool in tools.items():
        if name in loaded_set:
            continue
        name_words = name.replace("_", " ").lower()
        haystack = f"{name_words} {tool.description or ''} {getattr(tool, 'category', '')}".lower()
        score = pack_boosts.get(name, 0)
        for w in words:
            if w in name_words:
                score += 5
            elif w in haystack:
                score += 1
        if score:
            scored.append((score, name))
    scored.sort(reverse=True)
    return [name for _score, name in scored[:limit]]


# ── Approval ─────────────────────────────────────────────────────────────────

PREFERENCES = "Lumen Chat User Preferences"


def tool_preferences(user: str) -> dict:
    if not frappe.db.has_column(PREFERENCES, "tool_preferences"):
        return {}
    raw = frappe.db.get_value(PREFERENCES, user, "tool_preferences")
    try:
        prefs = json.loads(raw) if raw else {}
    except ValueError:
        prefs = {}
    return prefs if isinstance(prefs, dict) else {}


def set_tool_preference(user: str, tool_name: str, preference: str) -> dict:
    from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
        LumenChatUserPreferences,
    )

    prefs = tool_preferences(user)
    if preference == "ask":
        prefs.pop(tool_name, None)
    else:
        prefs[tool_name] = preference
    LumenChatUserPreferences.get_or_create_preferences(user).db_set("tool_preferences", json.dumps(prefs))
    return {"success": True, "tool_name": tool_name, "preference": preference}


def read_only_map(names: list[str]) -> dict:
    from lumen_assistant.chat.api.tools import _resolve_read_only_map

    return _resolve_read_only_map(names, _registry())


# ── Execution ────────────────────────────────────────────────────────────────


def execute(name: str, args: dict, tools: dict) -> tuple[str, str]:
    """Run one registry tool as the session user inside a savepoint.

    Returns (status, text): status is ``success`` or ``error``; text is the result as the model
    reads it, fenced as untrusted data. A failure rolls back to the savepoint and the turn goes on.
    """
    from lumen_assistant.utils import audit_trail
    from lumen_assistant.utils.untrusted_output import fence_fields, with_notice

    tool = tools.get(name)
    if tool is None:
        return "error", _("Unknown tool {0}. Call find_tools to look for one.").format(name)
    savepoint = f"lumen_tool_{frappe.generate_hash(length=8)}"
    frappe.db.savepoint(savepoint)
    from lumen_assistant.chat.customisation_queue import maybe_queue, snapshot_before

    queued = maybe_queue(name, args or {})
    if queued:
        status = "success" if queued.get("success") else "error"
        return status, json.dumps(queued, default=str, ensure_ascii=False)
    frappe.local.lumen_change_before = snapshot_before(name, args or {})
    failed_rows: list[dict] = []
    frappe.local.lumen_deferred_audit = failed_rows
    try:
        result = _registry().execute_tool(name, args or {})
        status = "success"
    except Exception as exc:
        frappe.db.rollback(save_point=savepoint)
        message = str(exc) or frappe.flags.error_message or type(exc).__name__
        return "error", json.dumps({"error": message}, ensure_ascii=False)
    finally:
        frappe.local.lumen_deferred_audit = None
        for row in failed_rows:
            audit_trail.log_tool_execution(**row)
    if isinstance(result, dict):
        result.pop("_image_content", None)
        fields = getattr(tool, "untrusted_fields", ()) or ()
        if fields:
            result = fence_fields(result, fields)
        result = with_notice(result)
    text = result if isinstance(result, str) else json.dumps(result, default=str, ensure_ascii=False)
    # Customisation change log. Called after a successful chat/MCP-backed tool run.
    if status == "success":
        try:
            from lumen_assistant.chat.customisation_queue import record_change, snapshot_before

            before = getattr(frappe.local, "lumen_change_before", None)
            record_change(name, args or {}, text, before)
            frappe.local.lumen_change_before = None
        except Exception:
            frappe.logger("lumen_assistant").warning("change log skipped", exc_info=True)
    return status, text


def _cap_skill_body(content: str, *, linked_tool: str | None) -> str:
    """Return at most LOAD_SKILL_MAX_CHARS of a skill body, with a see-also footer when truncated."""
    max_chars = constants.LOAD_SKILL_MAX_CHARS
    if not content or len(content) <= max_chars:
        return content or ""
    note_parts = [
        _(
            "Body truncated to {0} characters. Call `load_skill` again on any skill id "
            "referenced above, or use `find_tools` for tool parameters."
        ).format(max_chars)
    ]
    if linked_tool:
        note_parts.append(_("Linked tool: `{0}` (look for a matching *-usage skill in the index).").format(linked_tool))
    note = "\n\n---\n" + " ".join(note_parts)
    budget = max(0, max_chars - len(note))
    return content[:budget].rstrip() + note


def load_skill(skill_id: str) -> str:
    from lumen_assistant.api.handlers.resources import SkillManager

    manager = SkillManager()
    skill = manager.get_accessible_skill(skill_id)
    if not skill:
        return json.dumps({"error": _("No skill named {0}.").format(skill_id)})
    content = manager.read_skill_content(skill_id)
    if skill.get("name"):
        manager.increment_usage(skill["name"])
    return _cap_skill_body(content or "", linked_tool=skill.get("linked_tool"))


def skills_index(user: str, loaded_tools: list[str] | None = None, *, tier: str | None = None) -> str:
    """Budgeted skill lines: prefer Workflow skills and tools not already loaded.

    Bodies still load on demand through load_skill. Truncates to SKILLS_INDEX_MAX_CHARS.
    """
    from lumen_assistant.api.handlers.resources import SkillManager

    skills = [
        s
        for s in SkillManager().get_user_accessible_skills(user)
        if s.get("skill_id") and s.get("status", "Published") == "Published"
    ]
    loaded = set(loaded_tools or ())

    def _priority(s: dict) -> tuple:
        stype = (s.get("skill_type") or "").lower()
        linked = s.get("linked_tool") or ""
        # Workflow first; Tool Usage for tools not yet in the declaration list; rest last.
        if stype == "workflow":
            bucket = 0
        elif linked and linked not in loaded:
            bucket = 1
        else:
            bucket = 2
        return (bucket, s.get("skill_id") or "")

    skills.sort(key=_priority)
    lines = []
    used = 0
    from lumen_assistant.chat.engine.tokens import policy

    budget = policy.skills_index_max_chars()
    if tier == policy.FAST:
        skills = [s for s in skills if (s.get("skill_type") or "").lower() == "workflow"]
        budget = min(budget, constants.SKILLS_INDEX_FAST_MAX_CHARS)
    for s in skills:
        line = f"- {s['skill_id']}: {(s.get('description') or s.get('title') or '').strip()[:80]}"
        extra = len(line) + (1 if lines else 0)
        if used + extra > budget:
            lines.append("- …more skills available via load_skill / find_tools")
            break
        lines.append(line)
        used += extra
    return "\n".join(lines)
