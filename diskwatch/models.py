from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Snapshot:
    date: date
    host: str
    used_gb: Decimal
    total_gb: Decimal
    inode_pct: Decimal


@dataclass(frozen=True)
class Alert:
    date: date
    rule_id: str
    host: str
    description: str
