"""Independent exact calculations. Seed 20260901, 250 histories x four rules."""
import random
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D
from fractions import Fraction as F
from pathlib import Path

from diskwatch.engine import evaluate
from diskwatch.loaders import load_rules, load_snapshots
from diskwatch.models import Snapshot
from diskwatch.rules import DailyGrowthRule, DaysToFullRule, InodeDivergenceRule, UtilizationRule

SEED = 20260901
DAY = timedelta(days=1)
START = date(2024, 2, 24)


def percent(row):
    return 100 * F(row.used_gb) / F(row.total_gb)


def utilization(rows, threshold, hysteresis):
    armed = True
    for row in rows:
        if percent(row) < F(threshold) - F(hysteresis):
            armed = True
        if armed and percent(row) >= threshold:
            yield row.date
            armed = False


def changes(window):
    return [F(b.used_gb) - F(a.used_gb) for a, b in zip(window, window[1:])]


def first_days(rows, length, qualifies):
    """Inspect each complete window from scratch, including its calendar span."""
    yesterday = False
    for end in range(length, len(rows)):
        window = rows[end - length:end + 1]
        complete = window[-1].date - window[0].date == length * DAY
        today = complete and qualifies(window)
        if today and not yesterday:
            yield window[-1].date
        yesterday = today


def growth(rows, minimum, length):
    return first_days(rows, length, lambda w: all(delta >= minimum for delta in changes(w)))


def forecast(rows, length, limit):
    def at_risk(window):
        average = sum(changes(window)) / length
        last = window[-1]
        remaining = F(last.total_gb) - F(last.used_gb)
        return average > 0 and remaining / average <= limit

    return first_days(rows, length, at_risk)


def divergence(rows, minimum):
    def gap(row):
        return F(row.inode_pct) - percent(row)

    for a, b in zip(rows, rows[1:]):
        if b.date - a.date == DAY and gap(a) < minimum <= gap(b):
            yield b.date


def history(rng):
    day = START
    used = D(30)
    for _ in range(rng.randint(2, 20)):
        day += rng.choice([1] * 8 + [2, 4]) * DAY
        total = rng.choice([D(100), D(80), D("120.5")])
        delta = rng.choice([-40, -5, 0, D("0.1"), D("5.5"), 10, 20])
        used = max(D(0), min(total, used + delta))
        inode = D(rng.randrange(1001)) / 10
        yield Snapshot(day, "db", used, total, inode)


def sample(used, inode=0, offset=0):
    return Snapshot(START + offset * DAY, "db", D(used), D(100), D(inode))


class DifferentialTests(unittest.TestCase):
    def test_exact_references(self):
        rng = random.Random(SEED)
        counts = [0] * 4
        for case in range(250):
            rows = list(history(rng))
            cases = [
                (UtilizationRule, utilization, (rng.choice([30, 60, D("85.5"), 100]), rng.choice([0, 3, 10]))),
                (DailyGrowthRule, growth, (rng.choice([0, D("5.5"), 10]), rng.randint(1, 4))),
                (DaysToFullRule, forecast, (rng.randint(1, 5), rng.choice([0, D("2.5"), 5, 10]))),
                (InodeDivergenceRule, divergence, (rng.choice([0, D("12.5"), 25]),)),
            ]
            for i, (cls, reference, args) in enumerate(cases):
                rule = cls("1", "db", *args)
                with self.subTest(seed=SEED, case=case, rule=rule, history=rows):
                    expected = list(reference(rows, *args))
                    actual = [alert.date for alert in evaluate(rows, [rule])]
                    self.assertEqual(expected, actual, f"expected {expected}, actual {actual}")
                    counts[i] += bool(expected)
        self.assertTrue(all(0 < n < 250 for n in counts), counts)

    def test_order_isolation_scaling_and_continuous_risk(self):
        rows = [sample(60, 65), sample(70, 90, 1), sample(80, 100, 2)]
        rules = [UtilizationRule("1", "db", 70, 0), DaysToFullRule("2", "db", 1, 3),
                 InodeDivergenceRule("3", "db", 20), DailyGrowthRule("4", "db", 10, 1)]
        alerts = evaluate(rows, rules)
        self.assertEqual([(a.date, a.rule_id) for a in alerts], [(START + DAY, i) for i in "1234"])
        shuffled = rows.copy()
        random.Random(SEED).shuffle(shuffled)
        self.assertEqual(evaluate(shuffled, rules), alerts)
        self.assertEqual(evaluate(rows, rules[::-1]), alerts)
        self.assertEqual(evaluate(rows, rules), alerts)
        self.assertEqual(evaluate(rows + [replace(rows[0], host="other")], rules), alerts)
        for factor in (D("0.01"), D("2.75"), D(1000)):
            scaled = [replace(r, used_gb=r.used_gb * factor, total_gb=r.total_gb * factor)
                      for r in rows]
            self.assertEqual(evaluate(scaled, rules[:3]), alerts[:3])

    def test_beyond_default_decimal_precision(self):
        below = "84." + "9" * 27
        tiny = "1e-30"
        for rule, rows in [
            (UtilizationRule("1", "db", 85, 0), [sample(below)]),
            (DailyGrowthRule("2", "db", 10, 1), [sample(tiny), sample(10, offset=1)]),
            (DaysToFullRule("3", "db", 1, 1), [sample(tiny), sample(50, offset=1)]),
            (InodeDivergenceRule("4", "db", 15), [sample(90, 90), sample(70, below, 1)]),
        ]:
            with self.subTest(rule=rule):
                self.assertEqual(evaluate(rows, [rule]), [])

    def test_malformed_and_empty_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data"
            for loader, data in [(load_rules, ""), (load_rules, '[{"id":1e99999999999999999999}]'),
                                 (load_snapshots, 'date,host,used_gb,total_gb,inode_pct\n"open')]:
                with self.subTest(data=data), self.assertRaises(ValueError):
                    path.write_text(data)
                    loader(path)

    def test_small_ambient_exponent_range(self):
        from decimal import localcontext
        with localcontext() as context:
            context.Emax = 2
            alerts = evaluate([sample(85)], [UtilizationRule("1", "db", 85, 0)])
            self.assertEqual([a.date for a in alerts], [START])
