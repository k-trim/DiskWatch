"""Render configured limits and align alert columns as in the assessment."""
from .rules import DailyGrowthRule, DaysToFullRule, InodeDivergenceRule, UtilizationRule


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
