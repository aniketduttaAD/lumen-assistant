# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

import hashlib
from unittest.mock import mock_open, patch

import frappe

from lumen_assistant.chat.engine import app_knowledge as ak
from lumen_assistant.chat.engine.app_knowledge.indexer import (
    RICH_SITE_RECORDS,
    SITE_RECORDS,
    _record_digest,
    index_app,
    index_site_records,
    record_rows,
    refetch,
)
from lumen_assistant.tests.base_test import BaseAssistantTest


class TestAppKnowledgeIndexer(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        if not frappe.db.table_exists(ak.ENTRY):
            self.skipTest("Lumen App Knowledge Entry is not on this site yet")

    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.app_version", return_value="test")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.app_root", return_value="/fake-app")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._write_sync")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._flush")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._known_hashes")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.iter_files")
    def test_index_app_skips_unchanged_file_hash(
        self, mock_iter, mock_known, _flush, _sync, _version, _root
    ):
        content = b"print('hello')\n"
        digest = hashlib.sha1(content).hexdigest()
        mock_known.return_value = {"sample.py": digest}
        mock_iter.return_value = [("sample.py", "/fake-app/sample.py")]
        with patch("builtins.open", mock_open(read_data=content)):
            result = index_app("lumen_assistant", full=False)
        self.assertEqual(result["parsed"], 0)
        self.assertEqual(result["removed"], 0)

    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.app_version", return_value="test")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.app_root", return_value="/fake-app")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._write_sync")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._delete_paths")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._known_hashes")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.iter_files")
    def test_index_app_removes_entries_for_deleted_files(
        self, mock_iter, mock_known, mock_delete_paths, _sync, _version, _root
    ):
        mock_known.return_value = {"removed.py": "deadbeef", "stays.py": "abcd"}
        mock_iter.return_value = []
        result = index_app("lumen_assistant", full=False)
        self.assertEqual(result["removed"], 2)
        mock_delete_paths.assert_called_once()
        gone = mock_delete_paths.call_args[0][1]
        self.assertEqual(sorted(gone), ["removed.py", "stays.py"])

    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.index_site_records", return_value=0)
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._record_status")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._index_apps")
    def test_refetch_custom_only_indexes_non_secondary_apps(self, mock_index, _status, mock_site):
        mock_index.return_value = {"apps": 0, "parsed": 0, "removed": 0}
        refetch(custom_only=True, full=False)
        apps = mock_index.call_args[0][0]
        installed = frappe.get_installed_apps()
        expected = [a for a in installed if ak.is_custom_app(a)]
        self.assertEqual(apps, expected)
        mock_site.assert_called_once()

    def test_site_records_cover_workflow_and_desk_customs(self):
        for doctype in (
            "Workflow",
            "DocType",
            "Notification",
            "Web Form",
            "Webhook",
            "Assignment Rule",
            "Letter Head",
            "Client Script",
            "Server Script",
        ):
            self.assertIn(doctype, SITE_RECORDS)
        self.assertIn("Workflow", RICH_SITE_RECORDS)

    def test_record_digest_unchanged_when_content_unchanged(self):
        doc = {"name": "CF-1", "label": "Test", "module": "Custom", "fieldname": "test_field"}
        _, rows = record_rows("Custom Field", doc, {"Custom": "my_custom_app"})
        first = _record_digest(rows)
        second = _record_digest(rows)
        self.assertEqual(first, second)

    @patch("lumen_assistant.chat.engine.app_knowledge.indexer._flush")
    @patch("lumen_assistant.chat.engine.app_knowledge.indexer.frappe.get_all")
    def test_index_site_records_skips_unchanged_hash(self, mock_get_all, _flush):
        doc = {"name": "CF-1", "label": "Test", "module": "Custom", "fieldname": "test_field"}
        _, rows = record_rows("Custom Field", doc, {"Custom": "my_custom_app"})
        content_hash = hashlib.sha1((rows[0].get("content") or "").encode()).hexdigest()[:16]

        def get_all_side_effect(doctype, *args, **kwargs):
            if doctype == ak.ENTRY:
                return [
                    {
                        "record_doctype": "Custom Field",
                        "record_name": "CF-1",
                        "content_hash": content_hash,
                    }
                ]
            if doctype == "Module Def":
                return [{"name": "Custom", "app_name": "my_custom_app"}]
            if doctype == "Custom Field":
                return [doc]
            return []

        mock_get_all.side_effect = get_all_side_effect
        with patch("lumen_assistant.chat.engine.app_knowledge.indexer.frappe.db.exists", return_value=True):
            with patch(
                "lumen_assistant.chat.engine.app_knowledge.indexer._record_fields",
                return_value=list(doc),
            ):
                updated = index_site_records()
        self.assertEqual(updated, 0)
