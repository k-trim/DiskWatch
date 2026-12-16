"""Read and validate the two input files before evaluating any alerts."""
import csv
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from .models import Snapshot
from .rules import (DIGITS_PER_SIDE, DailyGrowthRule, DaysToFullRule,
                    InodeDivergenceRule, UtilizationRule)


COLUMNS = ("date", "host", "used_gb", "total_gb", "inode_pct")
RULES = {
    "utilization_pct": (UtilizationRule, ("threshold_pct", "hysteresis_pct")),
    "daily_growth_gb": (DailyGrowthRule, ("min_delta_gb", "streak_days")),
    "days_to_full": (DaysToFullRule, ("lookback_days", "max_days_left")),
    "inode_divergence": (InodeDivergenceRule, ("min_gap_pct",)),
}


def _identifier(value, name):
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "\r\n"):
        raise ValueError(f"invalid {name}")
    return value.strip()


def _check_range(number, name):
    """Bound both arithmetic precision and the size of fixed-point output."""
    if not number.is_finite():
        raise ValueError(f"non-finite {name}")
    if number.adjusted() >= DIGITS_PER_SIDE or number.as_tuple().exponent < -DIGITS_PER_SIDE:
        raise ValueError(f"{name} exceeds {DIGITS_PER_SIDE} digits on either side of the decimal point")


def _measurement(value, name):
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        raise ValueError(f"invalid {name}")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"invalid {name}") from None
    _check_range(number, name)
    return number


def _snapshot(row):
    for key in COLUMNS:
        if not row.get(key):
            raise ValueError(f"missing {key}")
    day = date.fromisoformat(row["date"])
    if day.isoformat() != row["date"]:
        raise ValueError("expected YYYY-MM-DD")
    host = _identifier(row["host"], "host")
    used, total, inode = (_measurement(row[key], key) for key in COLUMNS[2:])
    if total <= 0:
        raise ValueError("total_gb must be positive")
    if not 0 <= used <= total:
        raise ValueError("used_gb must be between 0 and total_gb")
    if not 0 <= inode <= 100:
        raise ValueError("inode_pct must be between 0 and 100")
    return Snapshot(day, host, used, total, inode)


def load_snapshots(path):
    snapshots = []
    seen = set()
    header = None
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            for fields in reader:
                if not fields or (len(fields) == 1 and not fields[0].strip()):
                    continue
                fields = [value.strip() for value in fields]
                if header is None:
                    header = fields
                    missing = set(COLUMNS).difference(header)
                    if missing:
                        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
                    if len(set(header)) != len(header) or "" in header:
                        raise ValueError("duplicate or empty column name")
                    continue
                if len(fields) > len(header):
                    raise ValueError("too many values")
                snapshot = _snapshot(dict(zip(header, fields)))
                key = (snapshot.host, snapshot.date)
                if key in seen:
                    raise ValueError(f"duplicate snapshot for {snapshot.host} on {snapshot.date}")
                seen.add(key)
                snapshots.append(snapshot)
        except (csv.Error, ValueError) as exc:
            raise ValueError(f"CSV row {reader.line_num}: {exc}") from exc
    if header is None:
        raise ValueError("missing CSV header")
    return snapshots


def _parameter(name, value):
    if name in ("streak_days", "lookback_days"):
        if type(value) is not int or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
        return value
    if type(value) not in (int, Decimal):
        raise ValueError(f"{name} must be a number")
    if name in ("hysteresis_pct", "max_days_left") and value < 0:
        raise ValueError(f"{name} cannot be negative")
    return value


def _check_numbers(value):
    """Check even ignored JSON fields while retaining the enclosing rule number."""
    if isinstance(value, Decimal):
        _check_range(value, "JSON number")
    if isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            _check_numbers(child)


def _rule(data):
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    _check_numbers(data)
    raw_id = data.get("id")
    rule_id = _identifier(str(raw_id) if type(raw_id) is int else raw_id, "id")
    host = _identifier(data.get("host"), "host")
    kind = data.get("type")
    if not isinstance(kind, str) or kind not in RULES:
        raise ValueError(f"unknown or missing rule type {kind!r}")
    cls, names = RULES[kind]
    params = {name: _parameter(name, data.get(name)) for name in names}
    return cls(rule_id, host, **params)


def _json_int(text):
    # Check width before converting potentially huge integer literals.
    if len(text.lstrip("-")) > DIGITS_PER_SIDE:
        return Decimal(text)  # Defer rejection until the rule index is known.
    return int(text)


def load_rules(path):
    with open(path, encoding="utf-8-sig") as stream:
        try:
            data = json.load(stream, parse_float=Decimal, parse_int=_json_int,
                             parse_constant=Decimal)
        except InvalidOperation as exc:
            raise ValueError("JSON number outside the Decimal range") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise ValueError("expected a JSON array of rules")
    rules = []
    seen = set()
    for index, item in enumerate(data, 1):
        try:
            rule = _rule(item)
            if rule.id in seen:
                raise ValueError(f"duplicate id {rule.id!r}")
        except ValueError as exc:
            raise ValueError(f"rule {index}: {exc}") from exc
        seen.add(rule.id)
        rules.append(rule)
    return rules
