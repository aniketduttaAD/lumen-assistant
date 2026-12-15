# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""User memory management. Memories are stored on the user's Lumen Chat User Preferences and are
written only when the user asks the assistant to remember something (the save_memory tool)."""

import frappe
from frappe import _

from lumen_assistant.chat.doctype.lumen_chat_project.lumen_chat_project import LumenChatProject
from lumen_assistant.chat.engine import local


@frappe.whitelist(methods=["GET"])
def list_memories(
    memory_type: str | None = None, limit: int = 50, offset: int = 0, project: str | None = None
):
    """List memories for the current user, or only those of one of their projects."""
    if project:
        LumenChatProject.owned(project)
    memories = local.list_memories(frappe.session.user, project)
    if memory_type:
        memories = [m for m in memories if m.get("memory_type") == memory_type]
    limit, offset = int(limit), int(offset)
    page = memories[offset : offset + limit]
    return {
        "memories": page,
        "pagination": {
            "total": len(memories),
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < len(memories),
        },
    }


@frappe.whitelist(methods=["POST"])
def delete_memory(memory_id: str | None = None):
    """Delete a single memory for the current user."""
    if not memory_id:
        frappe.throw(_("memory_id is required"), frappe.ValidationError)
    return local.delete_memory(frappe.session.user, memory_id)


@frappe.whitelist(methods=["POST"])
def update_memory(memory_id: str | None = None, content: str | None = None):
    """Update a memory's content for the current user."""
    if not memory_id:
        frappe.throw(_("memory_id is required"), frappe.ValidationError)
    if not content or not content.strip():
        frappe.throw(_("content is required"), frappe.ValidationError)
    return local.update_memory(frappe.session.user, memory_id, content)


@frappe.whitelist(methods=["POST"])
def clear_project_memories(project: str):
    """Delete every memory stored for one of the current user's projects."""
    LumenChatProject.owned(project)
    return local.delete_memories(frappe.session.user, project)


@frappe.whitelist(methods=["POST"])
def delete_all_memories():
    """Delete all memories for the current user."""
    return local.delete_memories(frappe.session.user)


@frappe.whitelist(methods=["GET"])
def get_memory_stats():
    """Get memory statistics for the current user."""
    return local.memory_stats(frappe.session.user)


@frappe.whitelist(methods=["GET"])
def get_memory_summary(force: bool = False):
    """A short profile written from the user's memories; None when there are none."""
    try:
        return local.memory_summary(frappe.session.user, force=force in (True, "true", "1", 1))
    except Exception as e:
        frappe.log_error(title="Lumen Chat memory summary", message=str(e))
        return None
