import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
CSV = EXAMPLES / "disk_usage.csv"
RULES = EXAMPLES / "rules.json"


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "input file"

    def cli(self, *args):
        return subprocess.run([sys.executable, ROOT / "alerts.py", *args],
                              cwd=self.path.parent, capture_output=True)

    def success(self, csv, rules, expected):
        result = self.cli(csv, rules)
        self.assertEqual((result.returncode, result.stderr, result.stdout), (0, b"", expected))

    def test_extended_example(self):
        self.success(CSV, RULES, (EXAMPLES / "expected_output.txt").read_bytes())

    def test_original_example(self):
        self.path.write_bytes(b"".join(CSV.read_bytes().splitlines(True)[:5]))
        self.success(self.path, RULES, b"2026-09-03  1  db-prod-01   utilization_pct >= 85%\n")

    def test_empty_results(self):
        self.path.write_bytes(CSV.read_bytes().splitlines(True)[0])
        self.success(self.path, RULES, b"")
        self.path.write_text("[]")
        self.success(CSV, self.path, b"")

    def test_invalid_input_never_prints_alerts(self):
        for data, is_csv, diagnostic in [(None, True, b"No such file"), ("{", False, b"JSON"),
                                         (CSV.read_text() + "bad\n", True, b"row 16")]:
            if data is not None:
                self.path.write_text(data)
            result = self.cli(self.path, RULES) if is_csv else self.cli(CSV, self.path)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(diagnostic, result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)

    def test_help_and_import(self):
        result = self.cli("--help")
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        self.assertIn(b"usage:", result.stdout)
        result = subprocess.run([sys.executable, "-c", "import alerts"], cwd=ROOT, capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_exact_validation_error(self):
        self.path.write_text('[{"id":"x","host":"db","type":"other"}]')
        result = self.cli(CSV, self.path)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, b"", b"error: rule 1: unknown or missing rule type 'other'\n"))
