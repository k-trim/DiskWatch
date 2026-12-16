from decimal import Decimal as D

from diskwatch.rules import UtilizationRule
from tests.helpers import RuleCase


class UtilizationTests(RuleCase):
    def test_first_reading_and_decimal_threshold(self):
        for value, expected in [("84.9999999999999999", []), ("85", [1]), ("90", [1])]:
            with self.subTest(value=value):
                self.check_days(UtilizationRule("1", "db", D(85), D(3)), [value], expected)

    def test_exact_lower_boundary_does_not_rearm(self):
        self.check_days(UtilizationRule("1", "db", D(85), D(3)),
                        [80, 85, 90, 82, 85, "81.99", 85], [2, 7])

    def test_missing_date_does_not_prove_recovery(self):
        self.check_days(UtilizationRule("1", "db", D(85), D(3)),
                        [85, 90, 81, 90], [1, 5], days=[1, 3, 4, 5])

    def test_zero_hysteresis_and_capacity_changes(self):
        self.check_days(UtilizationRule("1", "db", D(85), D(0)),
                        [85] * 4, [1, 4], totals=[100, 100, 200, 100])
