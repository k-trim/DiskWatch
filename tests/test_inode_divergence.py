from decimal import Decimal as D

from diskwatch.rules import InodeDivergenceRule
from tests.helpers import RuleCase


class InodeTests(RuleCase):
    def test_requires_observed_below_to_high_crossing(self):
        self.check_days(InodeDivergenceRule("4", "db", D(25)), [60] * 8,
                        [4, 8], inodes=[90, 85, "84.9999999999999999", 85, 90, 85, 84, 87])

    def test_negative_gap_is_not_absolute(self):
        self.check_days(InodeDivergenceRule("4", "db", D(25)), [60, 60], [],
                        inodes=[50, 20])

    def test_capacity_change_can_create_crossing(self):
        self.check_days(InodeDivergenceRule("4", "db", D(25)), [60, 60], [2],
                        totals=[100, 120], inodes=[75, 75])

    def test_no_crossing_across_missing_day(self):
        self.check_days(InodeDivergenceRule("4", "db", D(25)), [60] * 4, [5],
                        inodes=[80, 90, 80, 85], days=[1, 3, 4, 5])
