import unittest
from datetime import date
from decimal import Decimal as D

from diskwatch.formatting import describe, format_alerts
from diskwatch.models import Alert
from diskwatch.rules import DailyGrowthRule, DaysToFullRule, InodeDivergenceRule, UtilizationRule


class FormattingTests(unittest.TestCase):
    def test_decimal_descriptions(self):
        for rule, expected in [
            (DailyGrowthRule("1", "x", D("1E-7"), 2), "daily_growth_gb >= 0.0000001GB (2d)"),
            (DaysToFullRule("1", "x", 3, D("10.00")), "days_to_full <= 10d (3d)"),
            (InodeDivergenceRule("1", "x", D("25.50")), "inode_divergence >= 25.5%"),
            (UtilizationRule("1", "x", D("90.0"), D(0)), "utilization_pct >= 90%"),
        ]:
            with self.subTest(rule=rule):
                self.assertEqual(describe(rule), expected)

    def test_long_fields(self):
        alert = Alert(date(2026, 1, 1), "abc123", "long-server-name", "message")
        self.assertEqual(format_alerts([alert]), "2026-01-01  abc123  long-server-name  message\n")
