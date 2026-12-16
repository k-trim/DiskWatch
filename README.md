# DiskWatch — Server Disk Capacity Monitor

DiskWatch checks daily server snapshots for high disk utilization, sustained daily growth, projected days to full and inode divergence. All four alerts are configurable.

## Requirements and usage

Python 3.9+ (tested locally on 3.9.6). Standard library only. No packages or build steps required.

The CSV records daily disk and inode usage per host. The JSON array specifies rule IDs, hosts, types and parameters.

Run from the project root.

```sh
python3 alerts.py examples/disk_usage.csv examples/rules.json
python3 alerts.py examples/disk_usage.csv examples/rules.json --explain
python3 -m unittest discover -s tests -v
```

Default output lists only triggered alerts by date then rule ID.

## Design and assumptions

DiskWatch sorts each host’s snapshots chronologically and keeps rule state independent. Forecasts use indexed window endpoints to calculate net growth in constant time. Utilization rearms only below the threshold minus hysteresis.

**Project assumptions.** Calendar gaps break growth streaks, invalidate forecast windows and prevent inode comparisons across gaps. Utilization state persists. Numeric IDs sort first, in numeric order. Duplicate host-date pairs or rule IDs are invalid. Numbers allow 100 digits per side of the decimal point.

## Verification

All 52 test methods passed, including boundary, regression and end-to-end tests. The example output matched byte-for-byte. Across 250 generated histories, 1,000 seeded comparisons checked firing dates against independent `Fraction` calculations.

## AI assistance and corrections

- I asked ChatGPT to analyse requirements, flag ambiguities and plan the architecture.
- I asked Codex CLI to write tests first, implement rules, validate inputs, integrate the CLI and explain alerts.
- I requested randomized differential tests against independent calculations and an external ChatGPT code review.

Regression tests showed that 28-digit `Decimal` arithmetic rounded values across thresholds, causing false alerts. ChatGPT flagged unbounded retries in the first fix. Codex derived a 402-digit precision budget from validated input limits.
