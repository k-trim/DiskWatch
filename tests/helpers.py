from datetime import date, timedelta
from decimal import Decimal as D
from unittest import TestCase

from diskwatch.models import Snapshot


class RuleCase(TestCase):
    def check_days(self, rule, used, expected, *, totals=None, inodes=None, days=None):
        """Expected alerts are one-based calendar days from the start of January."""
        days = days or range(1, len(used) + 1)
        totals = totals or [100] * len(used)
        inodes = inodes or [0] * len(used)
        for column in (days, totals, inodes):
            self.assertEqual(len(column), len(used))
        history = [
            Snapshot(date(2026, 1, day), "db", D(value), D(total), D(inode))
            for day, value, total, inode in zip(days, used, totals, inodes)
        ]
        actual = []
        consecutive = 0
        for i, row in enumerate(history):
            if i and row.date - history[i - 1].date != timedelta(days=1):
                consecutive = 0
            consecutive += 1
            if rule.evaluate(history, i, consecutive):
                actual.append(row.date.day)
        self.assertEqual(actual, expected)
