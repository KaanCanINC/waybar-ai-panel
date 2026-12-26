import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import claude
import panel


class Tests(unittest.TestCase):
    def test_display(self):
        data = {
            "primary": {"used_percent": 76, "resets_at": 200},
            "secondary": {"used_percent": 91, "resets_at": 300},
        }
        for period, label in [
            ("primary", "warning"),
            ("secondary", "critical"),
            ("both", "critical"),
        ]:
            self.assertEqual(
                panel.display("codex", period, 90, data, 100)["class"][1], label
            )
        self.assertEqual(panel.display("codex", "both", 90, data, 300)["text"], "—")

    def test_codex(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ", CODEX_HOME=d):
            path = Path(d) / "sessions/2026/12/20"
            path.mkdir(parents=True)
            limits = {"limit_id": "codex", "primary": {"used_percent": 17}}
            line = json.dumps(
                {
                    "type": "event_msg",
                    "timestamp": "2026-12-20T00:00:00Z",
                    "payload": {"rate_limits": limits},
                }
            )
            (path / "a.jsonl").write_text(line + '\n{"rate_limits":')
            self.assertEqual(panel.quota()[1], limits)

    def test_claude(self):
        data = {"five_hour": {"utilization": 22, "resets_at": "2026-12-20T00:00:00Z"}}
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(claude, "load_token", return_value=("mock", None)),
            patch.object(claude, "fetch", return_value=data) as fetch,
        ):
            cache = Path(d)
            result = claude.read_usage(cache)
            self.assertEqual(result[1]["primary"]["used_percent"], 22)
            (cache / "ai-panel-claude.json").write_text(json.dumps(result))
            self.assertEqual(claude.read_usage(cache), result)
            fetch.assert_called_once()

    def test_failure(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(claude, "load_token", return_value=("mock", None)),
            patch.object(claude, "fetch", side_effect=OSError) as fetch,
        ):
            for _ in range(2):
                self.assertEqual(claude.read_usage(Path(d)), (0, {}))
            fetch.assert_called_once()
