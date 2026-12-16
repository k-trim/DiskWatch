import unittest
from datetime import date
from decimal import Decimal as D

from diskwatch.engine import evaluate
from diskwatch.models import Snapshot
from diskwatch.rules import DailyGrowthRule, UtilizationRule


def row(day, host, used):
    return Snapshot(date.fromisoformat(day), host, D(used), D(100), D(0))


class EngineTests(unittest.TestCase):
    def test_global_order_and_fresh_state(self):
        rows = [row("2026-01-02", "b", 90), row("2026-01-02", "a", 95),
                row("2026-01-01", "b", 85)]
        rules = [UtilizationRule(i, "a", D(90), D(1)) for i in ("z", "10", "2", "A", "02")]
        rules += [UtilizationRule("20", "b", D(85), D(1)),
                  UtilizationRule("3", "b", D(90), D(1))]
        rules[0].evaluate([rows[1]], 0, 1)
        for _ in range(2):
            alerts = evaluate(rows, rules)
            self.assertEqual([a.rule_id for a in alerts], ["20", "02", "2", "3", "10", "A", "z"])
            self.assertEqual([a.date.day for a in alerts], [1] + [2] * 6)

    def test_leap_day_gap_and_year_rollover(self):
        days = ["2024-02-28", "2024-02-29", "2024-03-01", "2024-12-31",
                "2025-01-01", "2025-01-02"]
        rows = [row(day, "db", i * 10) for i, day in enumerate(days)]
        rules = [DailyGrowthRule("1", "db", D(10), 2)]
        self.assertEqual([a.date.isoformat() for a in evaluate(rows[::-1], rules)],
                         ["2024-03-01", "2025-01-02"])

    def test_unmatched_host(self):
        self.assertEqual(evaluate([row("2026-01-01", "a", 100)],
                                  [UtilizationRule("1", "b", D(50), D(0))]), [])
