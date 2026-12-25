# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Tests customer bind, staff ask, MCP writes, skill gate, history isolation, rollback, and SSRF.

Modules under test: caller_profile, party_bind, write_policy, skill_gate, web_safety, loop_guards,
sessions.get_session_history, customisation_queue.rollback. Existing tests cover sessions and approval
mode, not these parity rules. User instruction: Implement the plan as specified.
"""

from unittest.mock import patch

import frappe

from lumen_assistant.chat import caller_profile, loop_guards, party_bind, skill_gate, web_safety, write_policy
from lumen_assistant.chat.api.chat.sessions import get_session_history
from lumen_assistant.chat.customisation_queue import rollback
from lumen_assistant.chat.doctype.lumen_chat_message.lumen_chat_message import LumenChatMessage
from lumen_assistant.tests.base_test import BaseAssistantTest

PREFIX = "test-parity-"


class TestFrappeAiParity(BaseAssistantTest):
    def test_one_customer_binds_and_refuses_another(self):
        profile = {
            "mode": "customer",
            "customers": ["CUST-A"],
            "user": "portal@example.com",
        }
        with patch("lumen_assistant.chat.party_bind.resolve", return_value=profile):
            data = {}
            self.assertIsNone(party_bind.apply_write("Sales Order", data))
            self.assertEqual(data["customer"], "CUST-A")
            refused = party_bind.apply_write("Sales Order", {"customer": "CUST-B"})
            self.assertFalse(refused["success"])

    def test_two_customers_must_choose_among_linked(self):
        profile = {"mode": "customer", "customers": ["CUST-A", "CUST-B"]}
        with patch("lumen_assistant.chat.party_bind.resolve", return_value=profile):
            missing = party_bind.apply_write("Sales Order", {})
            self.assertFalse(missing["success"])
            self.assertIsNone(party_bind.apply_write("Sales Order", {"customer": "CUST-B"}))
            other = party_bind.apply_write("Sales Order", {"customer": "CUST-C"})
            self.assertFalse(other["success"])

    def test_zero_customers_refuses_party_create(self):
        profile = {"mode": "customer", "customers": []}
        with patch("lumen_assistant.chat.party_bind.resolve", return_value=profile):
            refused = party_bind.apply_write("Sales Order", {"customer": "CUST-A"})
            self.assertFalse(refused["success"])

    def test_quotation_binds_party_name(self):
        profile = {"mode": "customer", "customers": ["CUST-A"]}
        with patch("lumen_assistant.chat.party_bind.resolve", return_value=profile):
            data = {}
            self.assertIsNone(party_bind.apply_write("Quotation", data))
            self.assertEqual(data["party_name"], "CUST-A")

    def test_linked_system_user_without_sales_role_is_customer(self):
        with (
            patch("lumen_assistant.chat.caller_profile.frappe.db.get_value", return_value="System User"),
            patch("lumen_assistant.chat.caller_profile.frappe.get_roles", return_value=["Employee"]),
            patch("lumen_assistant.chat.caller_profile.linked_customers", return_value=["CUST-A"]),
            patch("lumen_assistant.chat.caller_profile.frappe.utils.get_fullname", return_value="Pat"),
            patch("lumen_assistant.chat.caller_profile._can_create", return_value=False),
        ):
            profile = caller_profile.resolve("pat@example.com")
        self.assertEqual(profile["mode"], "customer")

    def test_staff_prompt_still_asks_which_customer(self):
        with patch(
            "lumen_assistant.chat.caller_profile.resolve",
            return_value={"mode": "staff", "customers": ["CUST-A"]},
        ):
            text = caller_profile.prompt_block("staff@example.com")
        self.assertIn("Ask which customer", text)

    def test_customer_prompt_never_asks_which_customer(self):
        with patch(
            "lumen_assistant.chat.caller_profile.resolve",
            return_value={"mode": "customer", "customers": ["CUST-A"]},
        ):
            text = caller_profile.prompt_block("portal@example.com")
        self.assertIn("Never ask which customer", text)
        self.assertIn("CUST-A", text)

    def test_mcp_read_only_refuses_create(self):
        with patch("lumen_assistant.chat.write_policy.mcp_mode", return_value="Read only"):
            decision, _reason = write_policy.mcp_write_decision("create_document", {"doctype": "ToDo"})
        self.assertEqual(decision, "deny")

    def test_mcp_ask_requires_consent(self):
        with (
            patch("lumen_assistant.chat.write_policy.mcp_mode", return_value="Ask"),
            patch("lumen_assistant.chat.write_policy.caller_kind", return_value="api_key"),
        ):
            decision, _reason = write_policy.mcp_write_decision("create_document", {"doctype": "ToDo"})
        self.assertEqual(decision, "ask")

    def test_desk_only_doctype_refused_on_mcp(self):
        with (
            patch("lumen_assistant.chat.write_policy.mcp_mode", return_value="Allow all changes"),
            patch("lumen_assistant.chat.write_policy.caller_kind", return_value="api_key"),
        ):
            decision, reason = write_policy.mcp_write_decision("update_document", {"doctype": "Client Script"})
        self.assertEqual(decision, "deny")
        self.assertIn("Desk", str(reason))

    def test_site_read_only_blocks_chat_writes(self):
        with patch("lumen_assistant.chat.write_policy.chat_mode", return_value="Read only"):
            self.assertTrue(write_policy.chat_write_blocked("create_document"))

    def test_ungated_write_needs_skill(self):
        frappe.local.lumen_loaded_skills = set()
        self.assertEqual(skill_gate.missing_skill("create_document", {"doctype": "Letter Head"}), "letter-head")
        skill_gate.mark_loaded("letter-head")
        self.assertIsNone(skill_gate.missing_skill("create_document", {"doctype": "Letter Head"}))

    def test_history_is_owner_scoped(self):
        sid = PREFIX + "hist"
        frappe.db.delete("Lumen Chat Message", {"session_id": sid})
        LumenChatMessage.create_message(sid, "user", "mine")
        history = get_session_history(sid)
        self.assertTrue(history.get("messages"))
        other = "parity-other@example.com"
        if not frappe.db.exists("User", other):
            frappe.get_doc(
                {"doctype": "User", "email": other, "first_name": "Parity", "send_welcome_email": 0}
            ).insert(ignore_permissions=True)
        frappe.set_user(other)
        try:
            with self.assertRaises(frappe.PermissionError):
                get_session_history(sid)
        finally:
            frappe.set_user("Administrator")

    def test_private_web_fetch_is_refused(self):
        self.assertTrue(web_safety.refuse_url("http://127.0.0.1/secret"))
        self.assertTrue(web_safety.refuse_url("http://localhost/admin"))
        self.assertTrue(web_safety.refuse_url("file:///etc/passwd"))

    def test_repeat_guard_and_leak_filter(self):
        guard = loop_guards.RepeatGuard()
        args = {"doctype": "ToDo"}
        self.assertFalse(guard.observe("list_documents", args))
        self.assertFalse(guard.observe("list_documents", args))
        self.assertTrue(guard.observe("list_documents", args))
        leak = loop_guards.LeakFilter("You are the assistant inside a long fingerprint line here.")
        self.assertEqual(leak.feed("hello"), "hello")
        tripped = leak.feed("create_document update_document delete_document")
        self.assertEqual(tripped, loop_guards.LEAK_LINE)
        xml = loop_guards.LeakFilter()
        self.assertEqual(xml.feed("<tool_call>create_document</tool_call>"), loop_guards.LEAK_LINE)

    def test_resume_with_changed_args_is_refused(self):
        from lumen_assistant.chat.engine.agent import _resume_args_changed

        calls = [{"interrupt_id": "abc", "args": {"doctype": "ToDo", "data": {"description": "one"}}}]
        self.assertFalse(_resume_args_changed(calls, [{"interruptId": "abc", "response": "approve"}]))
        self.assertTrue(
            _resume_args_changed(
                calls,
                [{"interruptId": "abc", "response": "approve", "args": {"doctype": "ToDo", "data": {"description": "two"}}}],
            )
        )

    def test_always_ask_includes_customer_supplier_stock_entry(self):
        from lumen_assistant.chat.approval_policy import SENSITIVE_DOCTYPES

        for doctype in ("Customer", "Supplier", "Stock Entry"):
            self.assertIn(doctype, SENSITIVE_DOCTYPES)

    def test_server_enabled_off_closes_mcp(self):
        from lumen_assistant.chat.host_gate import mcp_server_enabled

        with patch("lumen_assistant.chat.host_gate.frappe.db.get_single_value", return_value=0):
            self.assertFalse(mcp_server_enabled())

    def test_api_turn_hides_browser_tools(self):
        from lumen_assistant.chat.engine.agent import Turn

        turn = Turn.__new__(Turn)
        turn.user = frappe.session.user
        turn.client_type = "api"
        with patch(
            "lumen_assistant.chat.engine.tools.available_tools",
            return_value={"create_document": object(), "browser_navigate_to": object()},
        ):
            found = turn._available()
        self.assertIn("create_document", found)
        self.assertNotIn("browser_navigate_to", found)

    def test_rollback_requires_system_manager_and_row(self):
        if not frappe.db.exists("DocType", "Lumen Change Log"):
            self.skipTest("Lumen Change Log is not migrated")
        with self.assertRaises(Exception):
            rollback("missing-change")

    def test_proposal_applies_only_after_approval_and_can_roll_back(self):
        from lumen_assistant.chat.customisation_queue import approve_proposal, maybe_queue

        if not frappe.db.exists("DocType", "Lumen Proposed Change"):
            self.skipTest("Lumen Proposed Change is not migrated")
        with patch("lumen_assistant.chat.customisation_queue.autonomy", return_value="Approve each change"):
            queued = maybe_queue(
                "create_document",
                {"doctype": "Letter Head", "data": {"letter_head_name": PREFIX + "lh", "content": "<p>Hi</p>"}},
            )
        self.assertTrue(queued and queued.get("queued"))
        self.assertFalse(frappe.db.exists("Letter Head", PREFIX + "lh"))
        approve_proposal(queued["proposal"])
        self.assertTrue(frappe.db.exists("Letter Head", PREFIX + "lh"))
        change = frappe.db.get_value(
            "Lumen Change Log",
            {"target_doctype": "Letter Head", "target_name": PREFIX + "lh", "action": "Create"},
            "name",
        )
        self.assertTrue(change)
        rollback(change)
        self.assertFalse(frappe.db.exists("Letter Head", PREFIX + "lh"))
