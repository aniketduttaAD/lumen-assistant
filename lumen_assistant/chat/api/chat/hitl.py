"""HITL pause inspection: the paused turn the engine stored for this session, if any.

Called by the chat frontend on ``ChatView`` mount, on socket reconnect,
and from the widget's init() so it can re-render the InteractionCard
after the user stepped away or the socket dropped.
"""

import frappe
from frappe import _


@frappe.whitelist(methods=["GET"])
def get_pending_interrupt(session_id: str) -> dict:
    """The pending pause as ``{pending: True, event, expires_at}``, or ``{pending: False}``.

    Only the caller's own conversation is read.
    """
    if not session_id:
        frappe.throw(_("session_id is required"))
    if not frappe.db.exists("Lumen Chat Conversation", {"name": session_id, "user": frappe.session.user}):
        return {"pending": False}

    from lumen_assistant.chat.engine.agent import pending_interrupt

    return pending_interrupt(session_id)
