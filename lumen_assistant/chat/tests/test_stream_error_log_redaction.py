import unittest
from unittest.mock import patch

from lumen_assistant.chat.api._helpers import (
    _redact_upstream_internals,
    _summarize_stream_error_for_log,
)
from lumen_assistant.chat.api.chat.helpers import _log_stream_error_detail

_LEGACY_TABLE = "tab" + "A" + "R Tenant User"
_LEGACY_STREAM = "A" + "R stream_error"


class TestRedactUpstreamInternals(unittest.TestCase):
    def test_strips_saas_table_name(self):
        raw = (
            '(1020, "Record has changed since last read in table '
            f"'{_LEGACY_TABLE}'; try restarting transaction\")"
        )
        out = _redact_upstream_internals(raw)
        self.assertNotIn(_LEGACY_TABLE, out)
        self.assertNotIn("Tenant User", out)
        self.assertIn("Record has changed since last read", out)

    def test_strips_backticked_table(self):
        out = _redact_upstream_internals(f"UPDATE `{_LEGACY_TABLE}` SET x=1")
        self.assertNotIn(_LEGACY_TABLE, out)
        self.assertIn("[internal table]", out)

    def test_strips_module_path(self):
        out = _redact_upstream_internals("hosted_runtime.agent.agent_pool.AgentPool failed")
        self.assertNotIn("hosted_runtime", out)

    def test_renames_legacy_stream_error_title(self):
        out = _redact_upstream_internals(f"{_LEGACY_STREAM}: LLM_UNAVAILABLE")
        self.assertNotIn(_LEGACY_STREAM, out)
        self.assertIn("Lumen Chat stream error", out)


class TestLogStreamErrorDetail(unittest.TestCase):
    def test_drops_detail_and_never_logs_table_names(self):
        data = {
            "error": "The AI is temporarily unavailable.",
            "error_code": "LLM_UNAVAILABLE",
            "_detail": (
                '(1020, "Record has changed since last read in table '
                f"'{_LEGACY_TABLE}'; try restarting transaction\")"
            ),
        }
        logged = {}

        def fake_log(*, title, detail):
            logged["title"] = title
            logged["detail"] = detail

        with patch("lumen_assistant.chat.api._helpers._log", side_effect=fake_log):
            _log_stream_error_detail(data)

        self.assertNotIn("_detail", data)
        self.assertEqual(logged["title"], "Lumen Chat stream error: LLM_UNAVAILABLE")
        self.assertNotIn(_LEGACY_TABLE, logged["detail"])
        self.assertNotIn(_LEGACY_STREAM, logged["title"])
        self.assertIn("LLM_UNAVAILABLE", logged["detail"])

    def test_summary_never_embeds_raw_exception(self):
        body = _summarize_stream_error_for_log("LLM_UNAVAILABLE")
        self.assertIn("LLM_UNAVAILABLE", body)
        self.assertNotIn(_LEGACY_TABLE, body)
        self.assertNotIn("1020", body)

    def test_skips_log_when_no_upstream_detail(self):
        logged = []
        with patch(
            "lumen_assistant.chat.api._helpers._log",
            side_effect=lambda **kw: logged.append(kw),
        ):
            _log_stream_error_detail({"error_code": "LLM_UNAVAILABLE"})
        self.assertEqual(logged, [])
