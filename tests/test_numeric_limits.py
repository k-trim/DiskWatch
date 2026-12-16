import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = "date,host,used_gb,total_gb,inode_pct\n"


class NumericTests(unittest.TestCase):
    def run_case(self, used="85", total="100", threshold="85"):
        with tempfile.TemporaryDirectory() as directory:
            csv = Path(directory) / "usage.csv"
            rules = Path(directory) / "rules.json"
            csv.write_text(HEADER + f"2026-01-01,db,{used},{total},50\n")
            rules.write_text('[{"id":"1","host":"db","type":"utilization_pct",'
                             f'"threshold_pct":{threshold},"hysteresis_pct":0}}]')
            return subprocess.run([sys.executable, ROOT / "alerts.py", csv, rules],
                                  capture_output=True, text=True, timeout=5)

    def rejected(self, result, location):
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(location, result.stderr)
        self.assertIn("error:", result.stderr)

    def test_reported_overflow(self):
        extreme = "1e999999999999999999"
        self.rejected(self.run_case(extreme, extreme), "row 2")

    def test_malformed_csv_numbers(self):
        for value in ("8_5", "85_", "8.5.0", "8e+"):
            with self.subTest(value=value):
                self.rejected(self.run_case(value), "used_gb")

    def test_fixed_point_limits(self):
        for threshold in ("1e-101", "1e100", "1" + "0" * 100, "0e-101"):
            with self.subTest(threshold=threshold):
                self.rejected(self.run_case(threshold=threshold), "rule 1")
        self.rejected(self.run_case("1e-101"), "row 2")

    def test_supported_scientific_notation_and_boundaries(self):
        result = self.run_case("+8.5e1", "1E+2", "8.50e1")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue(result.stdout.endswith("utilization_pct >= 85%\n"))
        result = self.run_case("1e99", "1e99", "1e-100")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue(result.stdout.endswith("0." + "0" * 99 + "1%\n"))
