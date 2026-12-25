# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Per-chat memory: isolation, tool-backed facts, compaction retention, and caps.

Callers: python -m unittest. Module under test: lumen_assistant.chat.engine.chat_memory.
No existing test covers chat_memory. Schema: goal, constraints, records, decisions, facts, open.
User instruction: i also need a memory layer or something in lumen chat which helps me retaining the memory per chat level in an optimised manner so complete context is there minimum to no hallicunations are there and proper context is maintained even after long coverstaions in per chat
"""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "engine" / "chat_memory.py"


def _load():
    spec = importlib.util.spec_from_file_location("lumen_chat_memory", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


memory = _load()


class TestChatMemory(unittest.TestCase):
    def test_tool_result_keeps_record_and_figure(self):
        extracted = memory.extract_tool(
            "get_document",
            {"doctype": "Sales Order", "name": "SAL-ORD-2026-00012"},
            json.dumps(
                {
                    "doctype": "Sales Order",
                    "name": "SAL-ORD-2026-00012",
                    "status": "To Deliver",
                    "customer": "CUST-0001",
                    "grand_total": 1500,
                }
            ),
        )
        names = {row["name"] for row in extracted["records"]}
        self.assertIn("SAL-ORD-2026-00012", names)
        self.assertTrue(any("grand_total=1500" in fact for fact in extracted["facts"]))

    def test_assistant_prose_does_not_store_a_total(self):
        extracted = memory.extract_text("model", "The order total is 999 and the status is Paid.")
        self.assertEqual(extracted["facts"], [])
        self.assertEqual(extracted["records"], [])

    def test_failed_tool_adds_nothing(self):
        extracted = memory.extract_tool(
            "get_document",
            {"doctype": "Sales Order", "name": "SAL-ORD-2026-00012"},
            '{"error": "not found"}',
            "error",
        )
        self.assertEqual(extracted["records"], [])
        self.assertEqual(extracted["facts"], [])

    def test_user_constraint_and_record_are_kept(self):
        extracted = memory.extract_text(
            "user",
            "Check SAL-ORD-2026-00012. Don't change the customer.",
        )
        self.assertIn("SAL-ORD-2026-00012", {row["name"] for row in extracted["records"]})
        self.assertTrue(any("Don't change the customer" in item for item in extracted["constraints"]))

    def test_render_requires_a_fresh_read(self):
        text = memory.render(
            memory.remember_turn(
                "Look at SAL-ORD-2026-00012",
                "I found the order.",
                [
                    {
                        "name": "get_document",
                        "input": {"doctype": "Sales Order", "name": "SAL-ORD-2026-00012"},
                        "status": "success",
                        "result": json.dumps(
                            {"doctype": "Sales Order", "name": "SAL-ORD-2026-00012", "grand_total": 1500}
                        ),
                    }
                ],
            )
        )
        self.assertIn("This chat only", text)
        self.assertIn("Re-read a record", text)
        self.assertIn("SAL-ORD-2026-00012", text)
        self.assertIn("1500", text)

    def test_compaction_fold_keeps_a_record_after_older_turns_drop(self):
        older = [
            [
                {"role": "user", "parts": [{"text": "Open SAL-ORD-2026-00012 and don't submit it."}]},
                {
                    "role": "model",
                    "parts": [
                        {
                            "function_response": {
                                "name": "get_document",
                                "response": {
                                    "result": json.dumps(
                                        {
                                            "doctype": "Sales Order",
                                            "name": "SAL-ORD-2026-00012",
                                            "status": "Draft",
                                        }
                                    )
                                },
                            }
                        }
                    ],
                },
            ]
        ]
        stored = memory.merge(memory.empty(), memory.extract_history(older))
        recent_only = memory.extract_history(
            [[{"role": "user", "parts": [{"text": "What was that order?"}]}]]
        )
        kept = memory.merge(stored, recent_only)
        rendered = memory.render(kept)
        self.assertIn("SAL-ORD-2026-00012", rendered)
        self.assertIn("don't submit it", rendered.lower())

    def test_chats_do_not_share_memory(self):
        rows = {
            "chat-a": {
                "user": "ann@example.com",
                "chat_memory": json.dumps({"goal": "Order A", "records": [{"name": "SAL-ORD-A"}]}),
            },
            "chat-b": {
                "user": "ann@example.com",
                "chat_memory": json.dumps({"goal": "Order B", "records": [{"name": "SAL-ORD-B"}]}),
            },
        }

        def fake_row(session_id):
            return rows.get(session_id)

        with patch.object(memory, "_row", side_effect=fake_row):
            first = memory.load("chat-a", "ann@example.com")
            second = memory.load("chat-b", "ann@example.com")
            stolen = memory.load("chat-a", "other@example.com")
        self.assertEqual(first["goal"], "Order A")
        self.assertEqual(second["goal"], "Order B")
        self.assertEqual(stolen["goal"], "")
        self.assertNotIn("SAL-ORD-B", {row["name"] for row in first["records"]})

    def test_caps_keep_the_newest_records(self):
        records = [
            {"doctype": "Item", "name": f"ITEM-{index:04d}", "note": "", "source": "tool"}
            for index in range(40)
        ]
        clipped = memory.parse({"records": records, "goal": "List items"})
        self.assertEqual(len(clipped["records"]), memory.MAX_RECORDS)
        self.assertEqual(clipped["records"][-1]["name"], "ITEM-0039")
        self.assertEqual(clipped["goal"], "List items")

    def test_answered_question_leaves_open_items(self):
        history = [
            [
                {"role": "user", "parts": [{"text": "Create the order"}]},
                {"role": "model", "parts": [{"text": "Which warehouse should I use?"}]},
            ],
            [
                {"role": "user", "parts": [{"text": "Use the main warehouse."}]},
                {"role": "model", "parts": [{"text": "The draft is ready."}]},
            ],
        ]
        extracted = memory.extract_history(history)
        self.assertEqual(extracted["open"], [])
        self.assertEqual(extracted["goal"], "Create the order")

    def test_summary_notes_do_not_replace_the_goal(self):
        base = memory.parse({"goal": "Check the draft order"})
        merged = memory.merge(base, memory.extract_notes("Earlier we opened SAL-ORD-2026-00012."))
        self.assertEqual(merged["goal"], "Check the draft order")
        self.assertIn("SAL-ORD-2026-00012", {row["name"] for row in merged["records"]})


if __name__ == "__main__":
    unittest.main()
