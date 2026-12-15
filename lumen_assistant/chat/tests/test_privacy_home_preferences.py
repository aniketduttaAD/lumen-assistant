# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""GDPR export and erasure cover the home-page preferences."""

from unittest.mock import patch

import frappe

from lumen_assistant.chat.api import privacy
from lumen_assistant.chat.home_preferences import HOME_SIGNALS_CACHE_KEY
from lumen_assistant.tests.base_test import BaseAssistantTest


class TestPrivacyHomePreferences(BaseAssistantTest):
    EMAIL = "privacy-home-prefs@example.com"

    def setUp(self):
        super().setUp()
        if not frappe.db.exists("User", self.EMAIL):
            frappe.get_doc(
                {"doctype": "User", "email": self.EMAIL, "first_name": "Privacy", "send_welcome_email": 0}
            ).insert(ignore_permissions=True)
        # Manufactured: production reaches this when a user saves Settings -> Home page.
        if not frappe.db.exists("Lumen Chat User Preferences", self.EMAIL):
            frappe.get_doc(
                {
                    "doctype": "Lumen Chat User Preferences",
                    "user": self.EMAIL,
                    "show_needs_you": 0,
                    "needs_you_count": 2,
                    "hidden_home_signals": '["approvals"]',
                    "show_suggested_prompts": 0,
                    "show_personalized_suggestions": 0,
                }
            ).insert(ignore_permissions=True)
        self.addCleanup(frappe.cache.hdel, HOME_SIGNALS_CACHE_KEY, self.EMAIL)
        self.addCleanup(frappe.set_user, "Administrator")
        # nosemgrep: frappe-setuser — the endpoints act on the session user
        frappe.set_user(self.EMAIL)

    def test_export_includes_the_home_preference_fields(self):
        prefs = privacy.export_my_data()["data"]["lumen"]["lumen_preferences"]
        self.assertIs(prefs["show_needs_you"], False)
        self.assertEqual(prefs["needs_you_count"], 2)
        self.assertEqual(prefs["hidden_home_signals"], ["approvals"])
        self.assertIs(prefs["show_suggested_prompts"], False)
        self.assertIs(prefs["show_personalized_suggestions"], False)

    def test_export_includes_what_the_user_opened_and_used(self):
        # Production writes this through save_discovery_state as the user opens and uses features.
        frappe.db.set_value(
            "Lumen Chat User Preferences",
            self.EMAIL,
            "discovery_state",
            '{"seen": ["knowledge"], "used": ["ask"], "coach_done": true}',
            update_modified=False,
        )
        state = privacy.export_my_data()["data"]["lumen"]["lumen_preferences"]["discovery_state"]
        self.assertEqual(state["seen"], ["knowledge"])
        self.assertEqual(state["used"], ["ask"])
        self.assertIs(state["coach_done"], True)

    def test_erase_drops_the_cached_home_payload(self):
        frappe.cache.hset(HOME_SIGNALS_CACHE_KEY, self.EMAIL, {"items": []})
        with patch("frappe.utils.password.check_password"):
            privacy.erase_my_data(password="pw")
        self.assertFalse(frappe.db.exists("Lumen Chat User Preferences", self.EMAIL))
        self.assertIsNone(frappe.cache.hget(HOME_SIGNALS_CACHE_KEY, self.EMAIL))
