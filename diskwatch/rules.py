from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from .models import Snapshot


@dataclass
class Rule:
    id: str
    host: str

    def evaluate(self, history: Sequence[Snapshot], index: int, consecutive_days: int) -> bool:
        """Return whether to emit an alert. Call once per host snapshot, in order.

        History is sorted and host-specific. Only entries through index are available
        for decisions. Consecutive days counts snapshots including today, starting at 1.
        """
        raise NotImplementedError(type(self).__name__)


@dataclass
class UtilizationRule(Rule):
    threshold_pct: Decimal
    hysteresis_pct: Decimal


@dataclass
class DailyGrowthRule(Rule):
    min_delta_gb: Decimal
    streak_days: int


@dataclass
class DaysToFullRule(Rule):
    lookback_days: int
    max_days_left: Decimal


@dataclass
class InodeDivergenceRule(Rule):
    min_gap_pct: Decimal
