from dataclasses import dataclass, field
from decimal import MAX_EMAX, MIN_EMIN, Decimal, Inexact, Overflow, Underflow, localcontext
from functools import wraps
from typing import Sequence

from .models import Snapshot


def _exact(method):
    """Retry a rounded calculation before it can update the rule's state.

    Rule arithmetic uses only addition, subtraction and multiplication of
    finite decimals, so increasing precision can recover the exact result.
    """
    @wraps(method)
    def evaluate(self, history, index, consecutive_days):
        with localcontext() as context:
            context.Emax, context.Emin = MAX_EMAX, MIN_EMIN
            context.traps[Inexact] = True
            while True:
                try:
                    return method(self, history, index, consecutive_days)
                except (Overflow, Underflow):
                    raise  # Exponent limits cannot be fixed by retrying precision.
                except Inexact:
                    context.prec *= 2

    return evaluate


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
    _active: bool = field(default=False, init=False)

    @_exact
    def evaluate(self, history: Sequence[Snapshot], index: int, consecutive_days: int) -> bool:
        """Only an observed reading below the reset boundary can rearm the rule."""
        row = history[index]
        scaled_usage = row.used_gb * 100
        if self._active:
            reset_pct = self.threshold_pct - self.hysteresis_pct
            if scaled_usage < reset_pct * row.total_gb:
                self._active = False
            return False

        self._active = scaled_usage >= self.threshold_pct * row.total_gb
        return self._active


@dataclass
class DailyGrowthRule(Rule):
    min_delta_gb: Decimal
    streak_days: int
    _streak: int = field(default=0, init=False)

    @_exact
    def evaluate(self, history: Sequence[Snapshot], index: int, consecutive_days: int) -> bool:
        """Count daily transitions and fire only when the streak first reaches its target."""
        if consecutive_days < 2:
            self._streak = 0
            return False

        growth = history[index].used_gb - history[index - 1].used_gb
        self._streak = self._streak + 1 if growth >= self.min_delta_gb else 0
        return self._streak == self.streak_days


@dataclass
class DaysToFullRule(Rule):
    lookback_days: int
    max_days_left: Decimal
    _active: bool = field(default=False, init=False)

    @_exact
    def evaluate(self, history: Sequence[Snapshot], index: int, consecutive_days: int) -> bool:
        """Detect entry into risk. N daily changes require N + 1 consecutive readings."""
        if consecutive_days <= self.lookback_days:
            self._active = False
            return False

        row = history[index]
        # Intermediate readings cancel when summing signed daily changes.
        net_growth = row.used_gb - history[index - self.lookback_days].used_gb
        remaining = row.total_gb - row.used_gb
        was_active = self._active
        self._active = (
            net_growth > 0
            and remaining * self.lookback_days <= self.max_days_left * net_growth
        )
        return self._active and not was_active


@dataclass
class InodeDivergenceRule(Rule):
    min_gap_pct: Decimal

    def _gap_met(self, row: Snapshot) -> bool:
        """Rearrange inode_pct - disk_pct >= min_gap_pct to avoid division."""
        return (row.inode_pct - self.min_gap_pct) * row.total_gb >= row.used_gb * 100

    @_exact
    def evaluate(self, history: Sequence[Snapshot], index: int, consecutive_days: int) -> bool:
        """Require an observed crossing from below the threshold since yesterday."""
        return (
            consecutive_days >= 2
            and not self._gap_met(history[index - 1])
            and self._gap_met(history[index])
        )
