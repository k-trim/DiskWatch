from decimal import Decimal as D

from diskwatch.rules import DaysToFullRule
from tests.helpers import RuleCase


class ForecastTests(RuleCase):
    def test_four_transitions_and_five_day_boundary(self):
        for last, expected in [("74.9999999999999999", []), (75, [5]), (76, [5])]:
            with self.subTest(last=last):
                self.check_days(DaysToFullRule("3", "db", 4, D(5)),
                                [55, 60, 65, 70, last], expected)

    def test_negative_delta_counts_toward_net_growth(self):
        # At day 4, 20 GB remaining / (10/3 GB per day) = 6 days.
        for limit, expected in [(5, []), (6, [4])]:
            with self.subTest(limit=limit):
                self.check_days(DaysToFullRule("3", "db", 3, D(limit)),
                                [70, 90, 75, 80], expected)

    def test_flat_or_negative_window_rearms_after_sustained_risk(self):
        for value in [80, 75]:
            with self.subTest(value=value):
                self.check_days(DaysToFullRule("3", "db", 1, D(5)),
                                [60, 70, 80, value, 100], [2, 5])

    def test_capacity_expansion_rearms_despite_positive_growth(self):
        self.check_days(DaysToFullRule("3", "db", 1, D(2)),
                        [70, 80, 90, 100], [2, 4], totals=[100, 100, 120, 120])

    def test_gap_invalidates_active_window_until_rebuilt(self):
        self.check_days(DaysToFullRule("3", "db", 2, D(5)),
                        [40, 50, 60, 70, 80, 90], [3, 7], days=[1, 2, 3, 5, 6, 7])

    def test_old_large_increase_leaves_rolling_window(self):
        self.check_days(DaysToFullRule("3", "db", 2, D(2)),
                        [10, 70, 71, 72, 90], [3, 5])
