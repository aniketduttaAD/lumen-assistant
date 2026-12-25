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

import frappe
from frappe import _
from frappe.model.document import Document

# Every LLM-metadata key that is persisted on a message row. Points 2-9 of the
# receipt persistence chain all spread from this list.
#
# Copying these by hand is how "provider" and "fallback_attempted" came to be
# permanently undefined in the client, and how model_breakdown came to be
# written but never parsed. One list, or the next field is lost the same way.
PERSISTED_LLM_KEYS = (
    "model",
    "tool_calls",
    "model_breakdown",
    "routing",
)


class LumenChatMessage(Document):
    """Lumen Chat Message - Stores individual messages in a session"""

    def before_insert(self):
        """Set timestamp and validate session"""
        if not self.timestamp:
            self.timestamp = frappe.utils.now()

        # Set user from session if not provided
        if not self.user:
            self.user = frappe.session.user

    def validate(self):
        """Validate message data"""
        self.validate_role()
        self.validate_context()
        if self.is_new():
            self.validate_session_owner()

    def validate_session_owner(self):
        """A row goes into its own user's chat only: the agent replays a chat's rows to the
        model as its history."""
        owner = frappe.db.get_value("Lumen Chat Conversation", {"session_id": self.session_id}, "user")
        if owner and owner != (self.user or frappe.session.user):
            frappe.throw(_("This chat belongs to another user."), frappe.PermissionError)

    def validate_role(self):
        """Ensure role is either 'user' or 'assistant'"""
        if self.role not in ["user", "assistant"]:
            frappe.throw(_("Role must be either 'user' or 'assistant'"))

    def validate_context(self):
        """Validate context fields if context_type is set.

        Context fields (doctype/name/url) are all optional even for
        Form/List/Report context types — messages may originate from
        contexts where those details are not yet available.
        """
        # No-op: context details are optional for all context_types.
        return

    def after_insert(self):
        from lumen_assistant.chat.doctype.lumen_chat_conversation.lumen_chat_conversation import (
            LumenChatConversation,
        )

        LumenChatConversation.touch(
            self.session_id,
            self.user,
            self.role,
            self.content,
            project=self.flags.get("conversation_project"),
            is_archived=self.is_archived or 0,
            message_name=self.name,
        )
        # Callers: Frappe after_insert on Lumen Chat Message. Fans the saved row to the user's other tabs. User instruction: Implement the plan as specified.
        try:
            frappe.publish_realtime(
                event="lumen_chat_message",
                message={
                    "session_id": self.session_id,
                    "name": self.name,
                    "role": self.role,
                    "content": self.content,
                    "message_id": self.message_id,
                },
                user=self.user,
            )
        except Exception:
            frappe.logger("lumen_assistant").warning("chat message fan-out failed", exc_info=True)

    @staticmethod
    def get_session_messages(session_id, limit=30, offset=0, user=None):
        """Get messages for a session with pagination, ordered by timestamp, with attachments.

        Returns the most recent messages (applies offset from the end).
        Returns dict with 'messages' and 'has_more' for pagination.

        Args:
                session_id: Conversation session ID.
                limit: Max messages to return.
                offset: Number of messages to skip from the end.
                user: When provided, restrict the query to messages owned by this user
                        (prevents cross-user IDOR). Pass ``None`` for admin/trusted callers
                        that explicitly need unfiltered access.
        """
        # Build filter dict — scope to user when provided
        base_filters: dict = {"session_id": session_id}
        if user:
            base_filters["user"] = user

        # Count total messages for this session (respecting user scope if set)
        total = frappe.db.count("Lumen Chat Message", base_filters)

        if total == 0:
            return None  # Signal to caller to try AR fallback

        # Calculate pagination — load from the end (most recent first)
        start = max(0, total - limit - offset)
        page_limit = min(limit, total - offset)

        if page_limit <= 0:
            return {"messages": [], "has_more": False}

        messages = frappe.get_all(
            "Lumen Chat Message",
            filters=base_filters,
            fields=[
                "name",
                "role",
                "content",
                "timestamp",
                "tool_calls",
                "blocks",
                "idx",
                "message_id",
                "aborted",
                "errored",
                # Without these the per-message cost chip only ever exists on
                # the live turn and vanishes on reload. The chip reads credits_used.
                "cost as credits_used",
                "tokens_prompt",
                "tokens_cached",
                "tokens_completion",
                "tokens_thinking",
                "tokens_total",
                "model",
                "model_breakdown",
                "routing",
            ],
            order_by="idx asc, timestamp asc",
            limit_start=start,
            limit_page_length=page_limit,
        )

        # Get attachments for each message
        for msg in messages:
            msg["attachments"] = frappe.get_all(
                "File",
                filters={"attached_to_doctype": "Lumen Chat Message", "attached_to_name": msg.name},
                fields=["name", "file_name", "file_url", "file_size"],
            )

        return {
            "messages": messages,
            "has_more": start > 0,
        }

    @staticmethod
    def create_message(
        session_id, role, content, context=None, llm_metadata=None, project=None, client_signals=None
    ):
        """Helper method to create a new message.

        ``content`` is allowed to be empty: streaming creates an assistant
        shell row up front (so a resume can find it by message_id) and the
        real text is backfilled when ``stream_complete`` fires. The shell
        insert therefore skips the mandatory-field check on ``content``;
        every other field is still validated normally.
        """
        # Get the next idx for this session
        last_msg = frappe.get_all(
            "Lumen Chat Message",
            filters={"session_id": session_id},
            fields=["idx"],
            order_by="idx desc",
            limit=1,
        )
        next_idx = (last_msg[0].idx + 1) if last_msg else 1

        doc = frappe.get_doc(
            {
                "doctype": "Lumen Chat Message",
                "session_id": session_id,
                "role": role,
                "content": content,
                "user": frappe.session.user,
                "timestamp": frappe.utils.now(),
                "idx": next_idx,
            }
        )

        # Add context if provided
        if context:
            doc.context_type = context.get("type")
            doc.context_doctype = context.get("doctype")
            doc.context_name = context.get("name")
            doc.context_url = context.get("url")

        # Dropped on insert until the column is migrated, like any field the meta lacks.
        if client_signals:
            doc.client_signals = client_signals

        # Add LLM metadata if provided (for assistant messages). Token and cost
        # totals are written by the engine (engine/tokens/meter.message_totals).
        if llm_metadata:
            for key in PERSISTED_LLM_KEYS:
                value = llm_metadata.get(key)
                # None means "this turn had nothing to say about it" — never
                # an instruction to erase what an earlier hop already wrote.
                if value is not None:
                    setattr(doc, key, value)

        # ignore_mandatory: assistant streaming shells start with empty content,
        # backfilled on stream_complete. Without this the reqd content field
        # raises MandatoryError and the shell — which the resume relies on — is
        # never created, cascading into a failed resume.
        # Only read when this message creates the conversation row; afterwards the
        # row's own project is the source of truth.
        doc.flags.conversation_project = project
        doc.insert(ignore_permissions=True, ignore_mandatory=not content)
        return doc
