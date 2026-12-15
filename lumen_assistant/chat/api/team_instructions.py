# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Team notes: instructions every chat on this site follows (Lumen Chat Settings.team_instructions)."""

import frappe
from frappe import _

from lumen_assistant.chat.engine import local


@frappe.whitelist(methods=["GET"])
def get_shared_knowledge():
    """The site's team notes."""
    return local.get_team_notes()


@frappe.whitelist(methods=["POST"])
def update_shared_knowledge(content: str | None = None):
    """Replace the team notes. System Manager only."""
    frappe.only_for("System Manager")
    return local.set_team_notes(content or "")


@frappe.whitelist(methods=["POST"])
def share_memory_to_knowledge(memory_id: str | None = None):
    """Add one of the caller's memories to the team notes. System Manager only, since the notes
    reach every user's chat."""
    if not memory_id:
        frappe.throw(_("memory_id is required"), frappe.ValidationError)
    frappe.only_for("System Manager")
    return local.share_memory_to_team(frappe.session.user, memory_id)
