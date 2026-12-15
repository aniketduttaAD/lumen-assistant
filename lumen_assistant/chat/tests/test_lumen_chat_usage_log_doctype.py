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

from lumen_assistant.tests.base_test import BaseAssistantTest


class TestLumenChatUsageLogDoctype(BaseAssistantTest):
    """The Lumen Usage Log DocType is migrated as Lumen Chat Usage Log."""

    def test_doctype_registered_with_renamed_name(self):
        meta = frappe.get_meta("Lumen Chat Usage Log")
        self.assertEqual(meta.name, "Lumen Chat Usage Log")

    def test_doctype_is_not_single(self):
        meta = frappe.get_meta("Lumen Chat Usage Log")
        self.assertFalse(meta.issingle)

    def test_doctype_module_is_chat(self):
        meta = frappe.get_meta("Lumen Chat Usage Log")
        self.assertEqual(meta.module, "Chat")

    def test_doctype_autoname_preserved(self):
        meta = frappe.get_meta("Lumen Chat Usage Log")
        self.assertEqual(meta.autoname, "format:USAGE-{YYYY}-{#####}")

    def test_python_controller_class_renamed(self):
        from lumen_assistant.chat.doctype.lumen_chat_usage_log.lumen_chat_usage_log import (
            LumenChatUsageLog,
        )

        # The controller class must be named LumenChatUsageLog, not LumenUsageLog.
        self.assertEqual(LumenChatUsageLog.__name__, "LumenChatUsageLog")

    def test_old_lumen_usage_log_name_not_used(self):
        """Safety check: old Lumen name must not resolve. Skips if Lumen is installed."""
        with self.assertRaises(frappe.DoesNotExistError):
            frappe.get_meta("Lumen Usage Log")
