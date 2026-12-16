"""Evaluate each host independently, then order all events for display."""
from collections import defaultdict
from dataclasses import replace

from .formatting import describe, explanation
from .models import Alert


def _alert_key(alert):
    """Numeric IDs first, breaking ties by spelling, then lexical IDs."""
    key = alert.rule_id
    if key.isdecimal():
        return alert.date, 0, int(key), key
    return alert.date, 1, 0, key


def evaluate(snapshots, rules, *, explain=False):
    histories = defaultdict(list)
    by_host = defaultdict(list)
    for row in snapshots:
        histories[row.host].append(row)
    for rule in rules:
        # Reconstruct from configuration only, resetting init=False state.
        by_host[rule.host].append(replace(rule))

    alerts = []
    for host, history in histories.items():
        if host not in by_host:
            continue
        history.sort(key=lambda row: row.date)
        consecutive_days = 0
        for index, row in enumerate(history):
            if index and (row.date - history[index - 1].date).days != 1:
                consecutive_days = 0
            consecutive_days += 1
            for rule in by_host[host]:
                if rule.evaluate(history, index, consecutive_days):
                    description = describe(rule)
                    if explain:
                        description += "\n  " + explanation(rule, history, index)
                    alerts.append(Alert(row.date, rule.id, host, description))
    return sorted(alerts, key=_alert_key)
