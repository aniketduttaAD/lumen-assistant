# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Local replacements for what the old hosted service used to keep: memories, the memory summary,
team notes and voice transcription. Storage is on existing DocTypes only."""

from __future__ import annotations

import hashlib
import json

import frappe
from frappe import _
from frappe.utils import now_datetime

from lumen_assistant.chat.engine.tokens import gateway

PREFERENCES = "Lumen Chat User Preferences"
MAX_MEMORIES = 200
MAX_MEMORY_CHARS = 500
MEMORY_TYPES = ("fact", "preference", "summary")


# ── Memories (Lumen Chat User Preferences.memories, JSON list) ─────────────────


def _prefs(user: str):
    from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
        LumenChatUserPreferences,
    )

    return LumenChatUserPreferences.get_or_create_preferences(user)


def list_memories(user: str, project: str | None = None) -> list[dict]:
    from lumen_assistant.chat.engine.context import user_memories

    memories = user_memories(user)
    if project:
        return [m for m in memories if m.get("project") == project]
    return memories


def _save(user: str, memories: list[dict]) -> None:
    _prefs(user).db_set("memories", json.dumps(memories, ensure_ascii=False))


def save_memory(user: str, content: str, memory_type: str = "fact", project: str | None = None) -> dict:
    content = (content or "").strip()[:MAX_MEMORY_CHARS]
    flags = (
        frappe.db.get_value(PREFERENCES, user, ["memory_consent", "processing_restricted"], as_dict=True)
        or {}
    )
    if not flags.get("memory_consent", 1) or flags.get("processing_restricted"):
        return {"saved": False, "error": "The user has turned memory off in Privacy settings."}
    if not content:
        return {"saved": False, "error": "Nothing to remember."}
    memories = list_memories(user)
    if any(m["content"].lower() == content.lower() for m in memories):
        return {"saved": False, "note": "Already remembered."}
    memory = {
        "memory_id": frappe.generate_hash(length=12),
        "content": content,
        "memory_type": memory_type if memory_type in MEMORY_TYPES else "fact",
        "created_at": str(now_datetime()),
    }
    if project:
        memory["project"] = project
    memories.append(memory)
    _save(user, memories[-MAX_MEMORIES:])
    return {"saved": True, "memory_id": memory["memory_id"]}


def update_memory(user: str, memory_id: str, content: str) -> dict:
    memories = list_memories(user)
    for memory in memories:
        if memory.get("memory_id") == memory_id:
            memory["content"] = content.strip()[:MAX_MEMORY_CHARS]
            _save(user, memories)
            return {"success": True, "memory": memory}
    frappe.throw(_("Memory not found"), frappe.DoesNotExistError)


def delete_memory(user: str, memory_id: str) -> dict:
    memories = list_memories(user)
    kept = [m for m in memories if m.get("memory_id") != memory_id]
    if len(kept) == len(memories):
        frappe.throw(_("Memory not found"), frappe.DoesNotExistError)
    _save(user, kept)
    return {"success": True, "deleted": 1}


def delete_memories(user: str, project: str | None = None) -> dict:
    memories = list_memories(user)
    kept = [m for m in memories if project and m.get("project") != project]
    _save(user, kept)
    return {"success": True, "deleted": len(memories) - len(kept)}


def memory_stats(user: str) -> dict:
    memories = list_memories(user)
    by_type = dict.fromkeys(MEMORY_TYPES, 0)
    for m in memories:
        by_type[m.get("memory_type", "fact")] = by_type.get(m.get("memory_type", "fact"), 0) + 1
    return {"total": len(memories), "by_type": by_type, "total_accesses": 0}


def memory_summary(user: str, force: bool = False) -> dict | None:
    """A short profile written by the fast model from the user's memories, cached until they change."""
    memories = list_memories(user)
    if not memories:
        return None
    digest = hashlib.sha256(json.dumps(memories, sort_keys=True).encode()).hexdigest()[:16]
    key = f"lumen_memory_summary:{user}:{digest}"
    cached = None if force else frappe.cache.get_value(key)
    if cached:
        return {"summary": cached, "stale": False}
    prompt = (
        "Write a short profile of this user from what they asked the assistant to remember. Use '## ' headings "
        "and '- ' bullets, plain English, no preamble.\n\n" + "\n".join(f"- {m['content']}" for m in memories)
    )
    text = gateway.short("summary", user=user, prompt=prompt)
    frappe.cache.set_value(key, text, expires_in_sec=7 * 24 * 3600)
    return {"summary": text, "stale": False}


# ── Team notes (Lumen Chat Settings.team_instructions) ─────────────────────────


def get_team_notes() -> dict:
    content = frappe.db.get_single_value("Lumen Chat Settings", "team_instructions") or ""
    return {"content": content, "embedding_status": "Completed", "total_chunks": 0, "document_id": None}


def set_team_notes(content: str) -> dict:
    frappe.db.set_single_value("Lumen Chat Settings", "team_instructions", content or "")
    return {"success": True, **get_team_notes()}


def share_memory_to_team(user: str, memory_id: str) -> dict:
    memory = next((m for m in list_memories(user) if m.get("memory_id") == memory_id), None)
    if not memory:
        frappe.throw(_("Memory not found"), frappe.DoesNotExistError)
    current = frappe.db.get_single_value("Lumen Chat Settings", "team_instructions") or ""
    addition = f"- {memory['content']}"
    if addition not in current:
        set_team_notes((current.rstrip() + "\n" + addition).strip())
    return {"success": True}


# ── Usage analytics (Lumen Chat Usage Log) ─────────────────────────────────────


def usage_analytics(days: int, user: str | None = None) -> dict:
    """Token use and cost for the last ``days`` days, for one user or the whole site.

    Shaped like the analytics screens expect; ``credits_consumed`` carries the cost in USD, since
    there are no credits any more."""
    from frappe.query_builder.functions import Count, Date, Sum
    from frappe.utils import add_days, getdate, today

    start = add_days(today(), -int(days))
    log = frappe.qb.DocType("Lumen Chat Usage Log")

    def grouped(*group):
        query = (
            frappe.qb.from_(log)
            .select(
                *group,
                Sum(log.tokens_prompt).as_("tokens_input"),
                Sum(log.tokens_completion + log.tokens_thinking).as_("tokens_output"),
                Sum(log.tokens_total).as_("tokens_actual"),
                Sum(log.cost).as_("credits_consumed"),
                Count("*").as_("request_count"),
            )
            .where(log.timestamp >= start)
        )
        if user:
            query = query.where(log.user == user)
        if group:
            query = query.groupby(*group)
        return [_numbers(row) for row in query.run(as_dict=True)]

    summary = grouped()[0]
    active = frappe.qb.from_(log).select(Count(log.user).distinct().as_("n")).where(log.timestamp >= start)
    if user:
        active = active.where(log.user == user)
    summary["active_users"] = active.run(as_dict=True)[0]["n"] or 0

    daily = grouped(Date(log.timestamp).as_("date"))
    for row in daily:
        row["date"] = str(getdate(row["date"]))
    daily.sort(key=lambda r: r["date"])

    by_model = [{**r, "model_id": r.pop("model")} for r in grouped(log.model)]
    by_source = [{**r, "source": (r.pop("purpose") or "turn").title()} for r in grouped(log.purpose)]
    total = sum(r["tokens_actual"] for r in by_source) or 1
    for row in by_source:
        row["share"] = round(row["tokens_actual"] * 100 / total)
    by_user = [{**r, "user_id": r.pop("user")} for r in grouped(log.user)] if not user else []

    return {
        "period": {"days": int(days), "start": str(start), "end": today()},
        "summary": summary,
        "daily": daily,
        "by_model": sorted(by_model, key=lambda r: -r["tokens_actual"]),
        "by_source": by_source,
        "by_user": sorted(by_user, key=lambda r: -r["tokens_actual"]),
    }


def _numbers(row: dict) -> dict:
    out = dict(row)
    for key in ("tokens_input", "tokens_output", "tokens_actual", "request_count"):
        out[key] = int(out.get(key) or 0)
    out["credits_consumed"] = round(float(out.get("credits_consumed") or 0), 4)
    return out
