from decimal import Decimal as D

from diskwatch.rules import DailyGrowthRule
from tests.helpers import RuleCase


class GrowthTests(RuleCase):
    def test_two_increases_require_three_readings(self):
        for used, expected in [([0], []), ([0, 40], []), ([0, 40, 80], [3]),
                               ([0, "39.9999999999999999", 80], [])]:
            with self.subTest(used=used):
                self.check_days(DailyGrowthRule("2", "db", D(40), 2), used, expected)

    def test_continuing_streak_fires_once_then_restarts(self):
        for reset in [20, 30, 39]:
            with self.subTest(reset=reset):
                self.check_days(DailyGrowthRule("2", "db", D(10), 2),
                                [0, 10, 20, 30, reset, 50, 60], [3, 7])

    def test_gap_requires_two_new_transitions(self):
        self.check_days(DailyGrowthRule("2", "db", D(10), 2),
                        [0, 10, 30, 40, 50], [6], days=[1, 2, 4, 5, 6])

    def test_single_decimal_increase(self):
        self.check_days(DailyGrowthRule("2", "db", D("0.1"), 1),
                        ["0.2", "0.3", "0.4"], [2])
