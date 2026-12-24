"""Spend ledger per _shared/LEDGER.md, with a cap check before live runs."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

PROJECT = "agent-patterns"
CAP_USD = 4.00
HEADER = [
    "timestamp",
    "project",
    "script",
    "provider",
    "model",
    "calls",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "cost_usd",
    "cost_source",
    "note",
]
COST_SOURCES = {"result_message", "api_usage_x_price", "openrouter_usage"}


class CapExceeded(RuntimeError):
    """Raised when a live run would start with the ledger at or above the cap."""


@dataclass
class LedgerRow:
    script: str
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float
    cost_source: str = "result_message"
    note: str = ""
    provider: str = "anthropic"
    project: str = PROJECT
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))

    def to_csv_dict(self) -> dict[str, str]:
        if self.cost_source not in COST_SOURCES:
            raise ValueError(f"unknown cost_source {self.cost_source!r}")
        d = asdict(self)
        d["cost_usd"] = f"{self.cost_usd:.6f}"
        d["note"] = self.note.replace(",", ";")
        return {k: str(d[k]) for k in HEADER}


def append_row(path: Path, row: LedgerRow) -> None:
    """Append one row, writing the header first if the file is new or empty."""
    path = Path(path)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(row.to_csv_dict())


def total_spend(path: Path) -> float:
    path = Path(path)
    if not path.exists():
        return 0.0
    with path.open(newline="") as f:
        return sum(float(r["cost_usd"] or 0) for r in csv.DictReader(f))


def check_cap(
    path: Path,
    planned_usd: float = 0.0,
    cap_usd: float = CAP_USD,
    max_spend_usd: float | None = None,
) -> float:
    """Return current spend; raise CapExceeded if spend is at the cap or the plan crosses it.

    With ``max_spend_usd`` (a sweep's hard stop, enforced by SpendGuard) the plan is the smaller
    of the estimate and the hard stop: the sweep cannot spend more than its hard stop."""
    spent = total_spend(path)
    if max_spend_usd is not None:
        planned_usd = min(planned_usd, max_spend_usd)
    if spent >= cap_usd:
        raise CapExceeded(f"ledger total ${spent:.4f} is at or above the ${cap_usd:.2f} cap")
    if spent + planned_usd > cap_usd:
        raise CapExceeded(
            f"planned ${planned_usd:.4f} on top of ${spent:.4f} would exceed the ${cap_usd:.2f} cap"
        )
    return spent
