# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Lumen Chat Settings.relay_in_background_job: schema default and install seed."""

import frappe

from lumen_assistant.chat.hooks import install
from lumen_assistant.tests.base_test import BaseAssistantTest

FIELD = "relay_in_background_job"


def _delete_singles_row(fieldname: str) -> None:
    singles = frappe.qb.DocType("Singles")
    frappe.qb.from_(singles).delete().where(
        (singles.doctype == "Lumen Chat Settings") & (singles.field == fieldname)
    ).run()
    frappe.clear_document_cache("Lumen Chat Settings")


class TestRelaySetting(BaseAssistantTest):
    def test_schema_default_is_off(self):
        df = frappe.get_meta("Lumen Chat Settings").get_field(FIELD)
        self.assertEqual((df.fieldtype, df.default), ("Check", "0"))

    def test_after_install_seeds_off_and_keeps_an_admin_choice(self):
        _delete_singles_row(FIELD)
        install.after_install()
        self.assertEqual(frappe.db.get_single_value("Lumen Chat Settings", FIELD), 0)
        frappe.db.set_single_value("Lumen Chat Settings", FIELD, 1)
        install.after_install()
        self.assertEqual(frappe.db.get_single_value("Lumen Chat Settings", FIELD), 1)
