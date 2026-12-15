# Lumen Assistant - JSON/XML chat attachment extraction tests
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0 License

"""JSON and XML pass the upload allowlist, so they have to reach Lumen too.
They used to fall through _detect_file_type as "unknown": dropped from the
prompt, and — now that failed extractions are logged — an Error Log per send.
XML is a data export (Tally writes XML), so like a spreadsheet only its summary
goes into the prompt; the full file stays on the server.
"""

import base64
from unittest.mock import patch

import frappe

from lumen_assistant.chat.api.chat.conversation_files import _describe, _file_text
from lumen_assistant.chat.api.chat.helpers import _attach_files_to_message
from lumen_assistant.chat.api.settings.uploads import upload_message_file
from lumen_assistant.tests.base_test import BaseAssistantTest


def _message_files_text(message_name: str) -> str:
    """What the model is shown for the files attached to one message."""
    files = frappe.get_all(
        "File",
        filters={"attached_to_doctype": "Lumen Chat Message", "attached_to_name": message_name},
        fields=["name", "file_name", "file_url", "file_size"],
    )
    return "\n\n".join(_describe(f, f"Content:\n{_file_text(f)}") for f in files)


class TestJsonXmlAttachments(BaseAssistantTest):
    def _assert_reaches_lumen(
        self, file_name: str, content_type: str, text: str, message_name: str, expected: tuple = ()
    ) -> str:
        with patch(
            "lumen_assistant.chat.api.settings.access.can_use_lumen",
            return_value={"can_use": True},
        ):
            result = upload_message_file(
                file_data=base64.b64encode(text.encode()).decode(),
                file_name=file_name,
                content_type=content_type,
            )
        _attach_files_to_message([result["file"]["file_url"]], message_name)
        logs_before = frappe.db.count("Error Log")

        extracted = _message_files_text(message_name)

        self.assertEqual(frappe.db.count("Error Log"), logs_before)
        self.assertIn(f"File: {file_name}", extracted)
        for snippet in expected or (text,):
            self.assertIn(snippet, extracted)
        return extracted

    # JSON and XML were dropped from chat uploads: only text, spreadsheets, PDF and images are allowed.
    def test_json_attachment_is_refused(self):
        self._assert_refused("customers.json", "application/json", '[{"customer_name": "Acme"}]')

    def test_xml_attachment_is_refused(self):
        self._assert_refused("customers.xml", "text/xml", "<customers><name>Acme</name></customers>")

    def _assert_refused(self, file_name: str, content_type: str, text: str):
        with patch(
            "lumen_assistant.chat.api.settings.access.can_use_lumen",
            return_value={"can_use": True},
        ), self.assertRaises(frappe.ValidationError):
            upload_message_file(
                file_data=base64.b64encode(text.encode()).decode(),
                file_name=file_name,
                content_type=content_type,
            )
