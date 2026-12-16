"""DiskWatch command-line entry point."""
import argparse
import sys

from diskwatch.engine import evaluate
from diskwatch.formatting import format_alerts
from diskwatch.loaders import load_rules, load_snapshots


def main():
    parser = argparse.ArgumentParser(description="Print disk capacity alerts in date and rule ID order.")
    parser.add_argument("snapshots", help="CSV file of daily host snapshots")
    parser.add_argument("rules", help="JSON array of alert rules")
    parser.add_argument("--explain", action="store_true",
                        help="show why each alert fired (~ marks rounded values)")
    args = parser.parse_args()
    try:
        snapshots = load_snapshots(args.snapshots)
        rules = load_rules(args.rules)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    sys.stdout.write(format_alerts(evaluate(snapshots, rules, explain=args.explain)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
