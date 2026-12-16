import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal as D, Inexact, localcontext
from pathlib import Path
from unittest.mock import patch

from diskwatch.engine import evaluate
from diskwatch.models import Snapshot
from diskwatch.rules import DaysToFullRule, UtilizationRule

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "examples/disk_usage.csv"
RULES = ROOT / "examples/rules.json"


def cli(*args):
    return subprocess.run([sys.executable, ROOT / "alerts.py", *args], capture_output=True)


class ExplainTests(unittest.TestCase):
    def test_headers_and_calculations(self):
        expected = (ROOT / "examples/expected_output.txt").read_bytes()
        self.assertEqual(cli(CSV, RULES).stdout, expected)
        result = cli(CSV, RULES, "--explain")
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        headers = [line for line in result.stdout.splitlines(True) if not line.startswith(b"  ")]
        self.assertEqual(b"".join(headers), expected)
        for detail in ("865 of 1000 GB", "86.5%", "hysteresis 3", "below 82%",
                       "350 to 390 GB", "increase 40 GB", "2 consecutive days",
                       "930 of 1000 GB", "70 GB remaining", "140 GB over 4 days",
                       "35 GB/day", "2 days left", "Inodes 95%", "disk 70%",
                       "gap rose from 24 to 25 percentage points"):
            self.assertIn(detail, result.stdout.decode())

    def test_once_per_snapshot_and_display_only_rounding(self):
        rows = [Snapshot(date(2026, 1, i), "db", D(i), D(3), D(0)) for i in (1, 2)]
        rule = UtilizationRule("1", "db", D("33.3334"), D("0.25"))
        with localcontext() as context, patch.object(
            UtilizationRule, "evaluate", autospec=True, side_effect=UtilizationRule.evaluate
        ) as call:
            context.traps[Inexact] = True
            alerts = evaluate(rows, [rule], explain=True)
            self.assertEqual(call.call_count, 2)
            self.assertTrue(context.traps[Inexact])
        self.assertEqual([a.date for a in alerts], [rows[1].date])
        self.assertFalse(rule._active)
        for text in ("~66.67%", "33.3334%", "below 33.0834%"):
            self.assertIn(text, alerts[0].description)

    def test_forecast_uses_unrounded_average(self):
        rows = [Snapshot(date(2026, 1, i), "db", D(i), D(6), D(0)) for i in (1, 2, 3, 4)]
        # Net growth 2 over three transitions, remaining 2, exactly three days left.
        rows[0] = Snapshot(rows[0].date, "db", D(2), D(6), D(0))
        alert, = evaluate(rows, [DaysToFullRule("1", "db", 3, 3)], explain=True)
        self.assertIn("~0.67 GB/day", alert.description)
        self.assertIn("3 days left", alert.description)

    def test_empty_and_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            for data, code in [("[]", 0), ("{", 1)]:
                path.write_text(data)
                normal = cli(CSV, path)
                result = cli(CSV, path, "--explain")
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (code, b"", normal.stderr))

    def test_zero_minimum_does_not_claim_flat_usage_rose(self):
        from diskwatch.rules import DailyGrowthRule
        rows = [Snapshot(date(2026, 1, i), "db", D(10), D(100), D(0)) for i in (1, 2)]
        alert, = evaluate(rows, [DailyGrowthRule("1", "db", 0, 1)], explain=True)
        self.assertNotIn("rose", alert.description)
        self.assertIn("1 day", alert.description)
