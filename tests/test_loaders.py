import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from diskwatch.loaders import load_snapshots, load_rules


class LoaderTests(unittest.TestCase):
    header = "date,host,used_gb,total_gb,inode_pct\n"
    rule = dict(id="01", host="db", type="daily_growth_gb", min_delta_gb=1, streak_days=2)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "input"

    def write(self, data):
        self.path.write_text(data, encoding="utf-8")
        return self.path

    def test_bom_extra_column_blanks_and_precision(self):
        rows = load_snapshots(self.write("\ufeff\n" + self.header.rstrip() + ",other\n\n"
                                         "2024-02-29, db ,0.10000000000000001,2.5,100,x\n"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].date, date(2024, 2, 29))
        self.assertEqual(rows[0].host, "db")
        self.assertEqual(rows[0].used_gb, Decimal("0.10000000000000001"))

    def test_bad_headers(self):
        for header in ("", "date,host\n", self.header.rstrip() + ",host\n"):
            with self.subTest(header=header), self.assertRaises(ValueError):
                load_snapshots(self.write(header))

    def test_bad_rows(self):
        for field, value in [(0, "2025-02-29"), (1, " "), (2, "-1"), (2, "NaN"),
                             (2, "3"), (3, "0"), (3, "-1"), (3, "Infinity"),
                             (4, "-1"), (4, "101"), (4, ""), (2, "abc")]:
            row = ["2024-01-01", "db", "1", "2", "10"]
            row[field] = value
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, "row 2"):
                load_snapshots(self.write(self.header + ",".join(row)))

    def test_duplicate_host_date(self):
        row = "2024-01-01,db,1,2,0\n"
        with self.assertRaisesRegex(ValueError, "row 3.*duplicate"):
            load_snapshots(self.write(self.header + row * 2))

    def test_precise_independent_rules(self):
        data = json.dumps([self.rule, dict(self.rule, id=2)]).replace(
            '"min_delta_gb": 1', '"min_delta_gb": 1.00000000000000001')
        a, b = load_rules(self.write(data))
        self.assertIsNot(a, b)
        self.assertEqual((a.id, b.id), ("01", "2"))
        self.assertIs(type(a.streak_days), int)
        self.assertEqual(a.min_delta_gb, Decimal("1.00000000000000001"))

    def test_invalid_configuration(self):
        for data in ("{", "{}", "null"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_rules(self.write(data))
        for change in [dict(type="other"), dict(host=""), dict(id=True), dict(streak_days=0),
                       dict(streak_days=1.5), dict(min_delta_gb=True), dict(min_delta_gb="1"),
                       dict(min_delta_gb=float("inf")), dict(min_delta_gb=float("nan")),
                       dict(type="days_to_full", lookback_days=-1, max_days_left=5)]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "rule 1"):
                load_rules(self.write(json.dumps([dict(self.rule, **change)])))

    def test_missing_fields_and_duplicate_ids(self):
        for bad in [None, self.rule] + [{k: v for k, v in self.rule.items() if k != key}
                                        for key in self.rule]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "rule 2"):
                load_rules(self.write(json.dumps([self.rule, bad])))

    def test_nonfinite_constant_in_extra_field(self):
        with self.assertRaisesRegex(ValueError, "rule 1"):
            load_rules(self.write(json.dumps([dict(self.rule, extra=float("nan"))])))
