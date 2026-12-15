# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""``initialize_spa`` names the zone of every naive server datetime (spec §8.6).

Frappe stores session ``last_activity`` and message ``timestamp`` naive, in the
site's system timezone. A client in another zone cannot place them without
knowing that zone, so every boot payload carries ``system_timezone``: the early
exit for a user who cannot chat yet as well as the full payload.
"""

import ast
import inspect
import textwrap
from contextlib import ExitStack
from unittest.mock import patch

import frappe

from lumen_assistant.tests.base_test import BaseAssistantTest

GATE_READY = {"can_use": True, "status": "ready", "show_widget": True, "is_admin": False, "preferences": {}}
GATE_NO_ROLE = {"can_use": False, "status": "no_role", "show_widget": False, "is_admin": False}


class TestInitializeSpaTimezone(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        frappe.set_user(self.make_throwaway_user("tz-member"))

    def tearDown(self):
        frappe.set_user("Administrator")
        super().tearDown()

    def _boot(self, gate: dict) -> dict:
        from lumen_assistant.chat.api import init as init_mod

        with ExitStack() as stack:
            stack.enter_context(
                patch("lumen_assistant.chat.api.settings.access.can_use_lumen", return_value=gate)
            )
            # Keep the quota read off the site's token counters.
            stack.enter_context(patch.object(init_mod, "_build_quota", return_value={}))
            return init_mod.initialize_spa()

    def test_the_early_exit_names_the_zone(self):
        payload = self._boot(GATE_NO_ROLE)

        self.assertIsNone(payload["user_auth"])
        self.assertEqual(payload["system_timezone"], frappe.utils.get_system_timezone())

    def test_the_full_payload_names_the_zone(self):
        payload = self._boot(GATE_READY)

        self.assertIsNotNone(payload["user_auth"])
        self.assertTrue(payload["system_timezone"])
        self.assertEqual(payload["system_timezone"], frappe.utils.get_system_timezone())

    def test_every_return_path_carries_the_key(self):
        from lumen_assistant.chat.api import init as init_mod

        tree = ast.parse(textwrap.dedent(inspect.getsource(init_mod.initialize_spa)))
        returns = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        ]
        self.assertGreaterEqual(len(returns), 2, "expected the early exit and the full payload")
        for node in returns:
            # A `**base` spread (key None) carries it: `base` is where the key is set.
            keys = [key.value if isinstance(key, ast.Constant) else None for key in node.value.keys]
            self.assertTrue(
                "system_timezone" in keys or None in keys, f"return at line {node.lineno} drops the key"
            )
