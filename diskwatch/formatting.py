"""Render configured limits and align alert columns as in the assessment."""
from decimal import Context, Decimal, localcontext
from fractions import Fraction

from .rules import (DIGITS_PER_SIDE, DailyGrowthRule, DaysToFullRule,
                    InodeDivergenceRule, UtilizationRule)


def _number(value):
    if isinstance(value, int):
        return str(value)
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def describe(rule):
    if isinstance(rule, UtilizationRule):
        return f"utilization_pct >= {_number(rule.threshold_pct)}%"
    if isinstance(rule, DailyGrowthRule):
        return f"daily_growth_gb >= {_number(rule.min_delta_gb)}GB ({rule.streak_days}d)"
    if isinstance(rule, DaysToFullRule):
        return f"days_to_full <= {_number(rule.max_days_left)}d ({rule.lookback_days}d)"
    if isinstance(rule, InodeDivergenceRule):
        return f"inode_divergence >= {_number(rule.min_gap_pct)}%"
    raise TypeError(f"unsupported rule class {type(rule).__name__}")


def format_alerts(alerts):
    id_width = max((len(a.rule_id) for a in alerts), default=1)
    host_width = max(11, max((len(a.host) for a in alerts), default=0))
    return "".join(
        f"{a.date}  {a.rule_id:<{id_width}}  {a.host:<{host_width}}  {a.description}\n"
        for a in alerts
    )


def _rounded(value):
    """Round an exact fraction to hundredths only at the point of display."""
    hundredths = round(value * 100)
    prefix = "" if hundredths == value * 100 else "~"
    return prefix + _number(Decimal(hundredths) / 100)


def _percent(row):
    return 100 * Fraction(row.used_gb) / Fraction(row.total_gb)


def _days(count):
    return "day" if count == 1 else "days"


def explanation(rule, history, index):
    """Read only measurements and settings after a confirmed firing."""
    row = history[index]
    capacity = f"{_number(row.used_gb)} of {_number(row.total_gb)} GB"
    with localcontext(Context(prec=2 * (2 * DIGITS_PER_SIDE + 1))):
        if isinstance(rule, UtilizationRule):
            reset = rule.threshold_pct - rule.hysteresis_pct
            return (f"Used {capacity} ({_rounded(_percent(row))}%). "
                    f"Utilization met the {_number(rule.threshold_pct)}% threshold while armed.\n"
                    f"  With hysteresis {_number(rule.hysteresis_pct)} percentage points, "
                    f"the rule rearms below {_number(reset)}%.")
        if isinstance(rule, DailyGrowthRule):
            previous = history[index - 1].used_gb
            increase = row.used_gb - previous
            n = rule.streak_days
            duration = "1 day" if n == 1 else f"{n} consecutive days"
            return (f"Used capacity went from {_number(previous)} to {_number(row.used_gb)} GB "
                    f"(increase {_number(increase)} GB).\n"
                    f"  The daily change met the minimum of "
                    f"{_number(rule.min_delta_gb)} GB/day for {duration}.")
        if isinstance(rule, DaysToFullRule):
            n = rule.lookback_days
            remaining = row.total_gb - row.used_gb
            net = row.used_gb - history[index - n].used_gb
            average = Fraction(net) / n
            left = Fraction(remaining) / average
            return (f"Used {capacity}, {_number(remaining)} GB remaining. "
                    f"Net growth {_number(net)} GB over {n} {_days(n)} "
                    f"({_rounded(average)} GB/day).\n"
                    f"  Estimate entered the risk range with {_rounded(left)} {_days(left)} left "
                    f"(limit {_number(rule.max_days_left)} {_days(rule.max_days_left)}).")
        if isinstance(rule, InodeDivergenceRule):
            previous = history[index - 1]
            before = Fraction(previous.inode_pct) - _percent(previous)
            now = Fraction(row.inode_pct) - _percent(row)
            return (f"Inodes {_number(row.inode_pct)}%, disk {_rounded(_percent(row))}%. "
                    f"The gap rose from {_rounded(before)} to {_rounded(now)} percentage points, "
                    f"crossing the {_number(rule.min_gap_pct)}-point threshold.")
    raise TypeError(f"unsupported rule class {type(rule).__name__}")
