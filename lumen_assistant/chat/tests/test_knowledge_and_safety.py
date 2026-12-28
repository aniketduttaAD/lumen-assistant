# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Knowledge fallback, custom-app routing, delete savepoints, and email permission.

Callers: the Frappe test runner. Existing coverage is test_app_knowledge_indexer.py and
test_write_ceiling.py; this file adds FULLTEXT fallback, override/report indexing, Custom Field
identity, delete commit, and email permission.
"""

from unittest.mock import patch

import frappe

from lumen_assistant.chat.engine import app_knowledge as ak
from lumen_assistant.chat.engine.app_knowledge.indexer import extract, record_rows
from lumen_assistant.chat.engine.tools import _intent_tools
from lumen_assistant.plugins.core.tools.delete_document import DocumentDelete
from lumen_assistant.plugins.core.tools.send_email import SendEmail
from lumen_assistant.tests.base_test import BaseAssistantTest


class TestKnowledgeAndSafety(BaseAssistantTest):
    def test_fulltext_empty_falls_back_to_like(self):
        like_rows = [{"symbol": "validate_credit", "title": "Credit"}]
        with (
            patch.object(ak, "_fulltext_index_ready", return_value=True),
            patch.object(ak, "_search_fulltext", return_value=[]),
            patch.object(ak, "_search_like", return_value=like_rows) as like,
        ):
            rows = ak.search("credit limit")
        self.assertEqual(rows, like_rows)
        like.assert_called_once()

    def test_override_controller_and_report_python_are_indexed(self):
        override = extract(
            "my_app",
            "my_app/overrides/sales_invoice.py",
            "class CustomSalesInvoice:\n    def validate(self):\n        return None\n\ndef helper():\n    return 1\n",
            "/tmp",
        )
        kinds = {row["kind"] for row in override}
        self.assertIn("controller", kinds)
        self.assertTrue(any(row["title"] == "helper" for row in override))

        report = extract(
            "my_app",
            "my_app/my_module/report/open_orders/open_orders.py",
            "def execute(filters=None):\n    return [], []\n",
            "/tmp",
        )
        self.assertEqual(report[0]["kind"], "report")
        self.assertIn("execute", report[0]["content"])

    def test_custom_field_index_keeps_field_identity(self):
        doc = {
            "name": "Customer-route_code",
            "label": "Route Code",
            "module": "Custom",
            "dt": "Customer",
            "fieldname": "route_code",
            "fieldtype": "Data",
            "reqd": 1,
            "default": "A1",
        }
        _, rows = record_rows("Custom Field", doc, {"Custom": "my_custom_app"})
        content = rows[0]["content"]
        self.assertIn("route_code", content)
        self.assertIn("Data", content)
        self.assertIn("reqd", content)

    def test_custom_app_question_starts_with_knowledge_tools(self):
        tools = _intent_tools("What does this custom app do on submit?")
        self.assertIsNotNone(tools)
        self.assertIn("search_app_knowledge", tools)
        self.assertIn("get_doctype_logic", tools)

    def test_delete_does_not_commit_inside_the_turn(self):
        tool = DocumentDelete()
        with (
            patch(
                "lumen_assistant.core.security_config.validate_document_access",
                return_value={"success": True},
            ),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe, "get_doc", return_value=object()),
            patch.object(frappe, "delete_doc"),
            patch.object(frappe.db, "commit") as commit,
        ):
            result = tool.execute({"doctype": "ToDo", "name": "TODO-1"})
        self.assertTrue(result["success"])
        commit.assert_not_called()

    def test_send_email_requires_communication_permission(self):
        tool = SendEmail()
        with patch.object(frappe, "has_permission", return_value=False):
            result = tool.execute(
                {"recipients": ["a@example.com"], "subject": "Hi", "message": "Hello"}
            )
        self.assertFalse(result["success"])
        self.assertIn("permitted", result["error"])
