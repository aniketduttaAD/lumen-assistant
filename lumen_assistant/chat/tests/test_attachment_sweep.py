# Lumen Assistant - orphaned chat attachment sweep tests
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0 License

import frappe
from frappe.utils import add_to_date, now

from lumen_assistant.chat.gate import clear_chat_gate_cache
from lumen_assistant.chat.scheduler.attachment_sweep import (
    sweep_orphan_chat_attachments,
)
from lumen_assistant.tests.base_test import BaseAssistantTest

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class TestChatAttachmentCustomField(BaseAssistantTest):
    def test_pending_flag_field_exists(self):
        df = frappe.get_meta("File").get_field("lumen_pending_chat_attachment")
        self.assertIsNotNone(df, "File-lumen_pending_chat_attachment fixture is not installed")
        self.assertEqual(df.fieldtype, "Check")


class TestChatAttachmentSweep(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        frappe.db.set_single_value("Lumen Settings", "enable_lumen_chat", 1)
        frappe.clear_cache()
        clear_chat_gate_cache()

    def _pending_file(self, age_hours: int, file_name: str = "shot.png") -> str:
        f = frappe.get_doc(
            {
                "doctype": "File",
                "file_name": file_name,
                "content": PNG,
                "is_private": 1,
                "folder": "Home/Attachments",
                "lumen_pending_chat_attachment": 1,
            }
        )
        f.insert(ignore_permissions=True)
        frappe.db.set_value(
            "File", f.name, "creation", add_to_date(now(), hours=-age_hours), update_modified=False
        )
        return f.name

    def test_deletes_pending_older_than_24h(self):
        orphan = self._pending_file(30)
        result = sweep_orphan_chat_attachments()
        self.assertFalse(frappe.db.exists("File", orphan))
        self.assertEqual(result["status"], "success")
        self.assertGreaterEqual(result["files_deleted"], 1)

    def test_keeps_recent_pending(self):
        recent = self._pending_file(2)
        sweep_orphan_chat_attachments()
        self.assertTrue(frappe.db.exists("File", recent))

    def test_keeps_cleared_flag_regardless_of_age(self):
        sent = self._pending_file(30)
        frappe.db.set_value("File", sent, "lumen_pending_chat_attachment", 0, update_modified=False)
        sweep_orphan_chat_attachments()
        self.assertTrue(frappe.db.exists("File", sent))

    def test_keeps_linked_file_even_if_flag_stuck(self):
        # A file that reached a message backs a live conversation. The
        # attached_to_name guard must protect it even when the flag failed to
        # clear — the flag alone is not a safe delete key.
        stuck = self._pending_file(30)
        frappe.db.set_value(
            "File",
            stuck,
            {"attached_to_doctype": "Lumen Chat Message", "attached_to_name": "LumenMSG-TEST-0001"},
            update_modified=False,
        )
        sweep_orphan_chat_attachments()
        self.assertTrue(frappe.db.exists("File", stuck))

    def test_noop_when_chat_disabled(self):
        orphan = self._pending_file(30)
        frappe.db.set_single_value("Lumen Settings", "enable_lumen_chat", 0)
        frappe.clear_cache()
        clear_chat_gate_cache()

        result = sweep_orphan_chat_attachments()

        self.assertEqual(result["status"], "chat_module_disabled")
        self.assertTrue(frappe.db.exists("File", orphan))
