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


class TestLumenChatSettingsDoctype(BaseAssistantTest):
    """The Lumen Settings DocType is migrated as Lumen Chat Settings."""

    def test_doctype_registered_with_renamed_name(self):
        meta = frappe.get_meta("Lumen Chat Settings")
        self.assertEqual(meta.name, "Lumen Chat Settings")

    def test_doctype_is_single(self):
        meta = frappe.get_meta("Lumen Chat Settings")
        self.assertTrue(meta.issingle)

    def test_doctype_module_is_chat(self):
        meta = frappe.get_meta("Lumen Chat Settings")
        self.assertEqual(meta.module, "Chat")

    def test_singleton_instance_loads(self):
        doc = frappe.get_single("Lumen Chat Settings")
        self.assertIsNotNone(doc)

    def test_python_controller_class_renamed(self):
        from lumen_assistant.chat.doctype.lumen_chat_settings.lumen_chat_settings import (
            LumenChatSettings,
        )

        # The controller class must be named LumenChatSettings, not LumenSettings.
        self.assertEqual(LumenChatSettings.__name__, "LumenChatSettings")
