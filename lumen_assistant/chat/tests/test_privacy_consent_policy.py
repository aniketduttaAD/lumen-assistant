# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Every user learns the site's memory-consent policy; only an admin sees the tenant block.

The policy is fixed on a self-hosted site (memory is opt-out and saved only when a user asks the
assistant to remember something), so ``get_privacy_config`` answers it from constants, with the
signed-in user's own state read from their ``Lumen Chat User Preferences`` row.
"""

import frappe

from lumen_assistant.tests.base_test import BaseAssistantTest


class TestPrivacyConsentPolicy(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        self.member = self.make_throwaway_user("consent-member")
        self.admin = self.make_throwaway_user("consent-admin", roles=("System Manager",))

    def tearDown(self):
        frappe.set_user("Administrator")
        super().tearDown()

    def _config_as(self, user: str) -> dict:
        from lumen_assistant.chat.api.privacy import get_privacy_config

        frappe.set_user(user)
        return get_privacy_config()

    def test_a_member_gets_the_policy_without_the_tenant_block(self):
        config = self._config_as(self.member)

        self.assertFalse(config["is_admin"])
        self.assertEqual(config["default_memory_consent"], "Opt-Out")
        self.assertNotIn("tenant", config)

    def test_an_admin_gets_the_policy_and_the_tenant_block(self):
        config = self._config_as(self.admin)

        self.assertTrue(config["is_admin"])
        self.assertEqual(config["default_memory_consent"], "Opt-Out")
        self.assertEqual(config["tenant"]["default_memory_consent"], "Opt-Out")

    def test_the_user_privacy_state_defaults_to_consent_given_and_nothing_restricted(self):
        state = self._config_as(self.member)["user_privacy"]

        self.assertTrue(state["memory_consent"])
        self.assertFalse(state["processing_restricted"])
        self.assertFalse(state["memory_consent_pending"])
