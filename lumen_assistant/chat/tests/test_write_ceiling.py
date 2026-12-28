# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Write ceilings, unscoped approval, and OAuth registration fallback."""

from unittest.mock import patch

from lumen_assistant.chat import approval_policy, write_policy
from lumen_assistant.tests.base_test import BaseAssistantTest
from lumen_assistant.utils.oauth_compat import _get_default_oauth_settings


class _Tool:
    def __init__(self, name):
        self.name = name

    def confirmation(self, _args):
        return None


class TestWriteCeiling(BaseAssistantTest):
    def test_mcp_read_only_refuses_import_and_crm_mail(self):
        with patch("lumen_assistant.chat.write_policy.mcp_mode", return_value="Read only"):
            for tool in ("start_import", "send_crm_email", "import_opening_stock", "run_migration_plan"):
                decision, _reason = write_policy.mcp_write_decision(tool, {})
                self.assertEqual(decision, "deny", tool)

    def test_chat_read_only_blocks_import(self):
        with patch("lumen_assistant.chat.write_policy.chat_mode", return_value="Read only"):
            self.assertTrue(write_policy.chat_write_blocked("start_import"))
            self.assertIsNone(write_policy.chat_write_blocked("get_document"))

    def test_unscoped_write_asks_unless_allow_all(self):
        tool = _Tool("import_opening_stock")
        with patch(
            "lumen_assistant.chat.write_policy.chat_mode", return_value="Auto-approve creates and updates"
        ):
            reason = approval_policy.approval_reason(
                tool, {"company": "Acme"}, read_only=False, preference=None, auto=True
            )
        self.assertIsNotNone(reason)
        self.assertEqual(reason["risk"], "unscoped_write")

        with patch("lumen_assistant.chat.write_policy.chat_mode", return_value="Auto-approve all changes"):
            allowed = approval_policy.approval_reason(
                tool, {"company": "Acme"}, read_only=False, preference=None, auto=True
            )
        self.assertIsNone(allowed)

    def test_crm_email_always_asks(self):
        tool = _Tool("send_crm_email")
        reason = approval_policy.approval_reason(
            tool,
            {"doctype": "CRM Lead", "name": "LEAD-1"},
            read_only=False,
            preference="always_allow",
            auto=True,
        )
        self.assertIsNotNone(reason)
        self.assertEqual(reason["risk"], "outbound_message")

    def test_oauth_fallback_disables_dynamic_registration(self):
        settings = _get_default_oauth_settings()
        self.assertFalse(settings.enable_dynamic_client_registration)
