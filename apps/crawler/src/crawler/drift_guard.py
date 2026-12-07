from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DriftGuardConfig:
    max_volume_drop_ratio: float = 0.50
    max_invalid_ratio: float = 0.20


@dataclass(frozen=True, slots=True)
class DriftGuardResult:
    tripped: bool
    reason: str | None
    details: dict[str, float | int | None]


def evaluate_drift_guard(
    *,
    items_scraped: int,
    items_invalid: int,
    previous_items_scraped: int | None,
    config: DriftGuardConfig | None = None,
) -> DriftGuardResult:
    """Evaluate ADR-0004 / Ticket 13 fail-safe schema-drift thresholds."""
    cfg = config or DriftGuardConfig()
    total_seen = items_scraped + items_invalid
    invalid_ratio = (items_invalid / total_seen) if total_seen > 0 else 0.0
    drop_ratio: float | None = None
    if previous_items_scraped is not None and previous_items_scraped > 0:
        drop_ratio = max(0.0, (previous_items_scraped - items_scraped) / previous_items_scraped)

    details: dict[str, float | int | None] = {
        "items_scraped": items_scraped,
        "items_invalid": items_invalid,
        "previous_items_scraped": previous_items_scraped,
        "drop_ratio": round(drop_ratio, 4) if drop_ratio is not None else None,
        "invalid_ratio": round(invalid_ratio, 4),
    }

    if items_scraped == 0:
        return DriftGuardResult(tripped=True, reason="zero_items_scraped", details=details)

    if drop_ratio is not None and drop_ratio > cfg.max_volume_drop_ratio:
        return DriftGuardResult(tripped=True, reason="volume_drop_exceeded", details=details)

    if invalid_ratio > cfg.max_invalid_ratio:
        return DriftGuardResult(tripped=True, reason="invalid_ratio_exceeded", details=details)

    return DriftGuardResult(tripped=False, reason=None, details=details)
