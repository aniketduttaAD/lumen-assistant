"""Chat search matching: typos are forgiven, codes and wildcards are not."""

from lumen_assistant.chat.api.chat.fuzzy import rank, snippet
from lumen_assistant.tests.base_test import BaseAssistantTest


class TestChatSearchMatching(BaseAssistantTest):
    def test_typo_still_finds_and_exact_ranks_first(self):
        exact, typo, miss = rank("invoice", ["send the invoice", "send the invocie", "stock levels"])
        self.assertEqual(exact, 1.0)
        self.assertTrue(0 < typo < exact)
        self.assertEqual(miss, 0.0)

    def test_every_word_has_to_match(self):
        self.assertEqual(rank("sales honey", ["sales order", "honey sales order"])[0], 0.0)
        self.assertGreater(rank("sales honey", ["sales order", "honey sales order"])[1], 0)

    def test_punctuation_is_matched_literally(self):
        self.assertEqual(rank("50%", ["growth was 50 units"]), [0.0])
        self.assertEqual(rank("SO-0001", ["see SO-0002"]), [0.0])

    def test_snippet_shows_the_match(self):
        self.assertIn("geolocation", snippet("geolocation", "x " * 100 + "bulk sync geolocation"))
