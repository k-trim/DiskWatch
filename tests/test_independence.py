from datetime import date
from decimal import Decimal as D
from unittest import TestCase

from diskwatch.models import Snapshot
from diskwatch.rules import UtilizationRule, DailyGrowthRule, DaysToFullRule, InodeDivergenceRule


class IndependentRulesTests(TestCase):
    def test_interleaved_configs_fire_on_different_days(self):
        history = [Snapshot(date(2026, 1, day), "db", D(used), D(100), D(inode))
                   for day, (used, inode) in enumerate([(60, 65), (70, 80), (80, 95)], 1)]
        pairs = [
            (UtilizationRule("1", "db", D(70), D(3)), UtilizationRule("2", "db", D(80), D(3))),
            (DailyGrowthRule("1", "db", D(10), 1), DailyGrowthRule("2", "db", D(10), 2)),
            (DaysToFullRule("1", "db", 1, D(3)), DaysToFullRule("2", "db", 2, D(3))),
            (InodeDivergenceRule("1", "db", D(10)), InodeDivergenceRule("2", "db", D(15))),
        ]
        for first, second in pairs:
            with self.subTest(rule=type(first).__name__):
                events = [(i + 1, rule.id) for i in range(3) for rule in (first, second)
                          if rule.evaluate(history, i, i + 1)]
                self.assertEqual(events, [(2, "1"), (3, "2")])
