"""Experimental weekly composite over supplied personal summary statistics.

Not used by recovery_score, alerts, reports or MCP. A daily SD is deliberately the denominator,
not the standard deviation of weekly means or a standard error. This is a descriptive design
choice, not a significance test or an established wellbeing measure.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Real

from app.analysis.evidence import Evidence, ToolError, Window


@dataclass(frozen=True)
class WeeklyScoreConfig:
    # Metric, weight, direction. These assumptions are provisional and configured together.
    metrics: tuple[tuple[str, float, int], ...] = (
        ("hrv_ms", 0.30, 1),
        ("resting_hr", 0.25, -1),
        ("sleep_minutes", 0.25, 1),
        ("respiratory_rate", 0.10, -1),
        ("steps", 0.10, 1),
    )
    cap: float = 2.0
    band: float = 0.5
    minimum_metrics: int = 3


DEFAULT_WEEKLY_SCORE = WeeklyScoreConfig()


def _finite(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ToolError(f"{label} must be a finite number")
    return float(value)


def _validate(config: WeeklyScoreConfig) -> set[str]:
    if any(not isinstance(row, tuple) or len(row) != 3 for row in config.metrics):
        raise ToolError("Each configured metric needs a name, weight and direction")
    names = [name for name, _, _ in config.metrics]
    if (
        not names
        or any(not isinstance(n, str) or not n for n in names)
        or len(set(names)) != len(names)
    ):
        raise ToolError("Configured metrics must have distinct nonempty names")
    weights = [_finite(w, "Weight") for _, w, _ in config.metrics]
    if any(w <= 0 for w in weights) or not math.isclose(sum(weights), 1, abs_tol=1e-12):
        raise ToolError("Positive weights must sum to one")
    if any(isinstance(sign, bool) or sign not in (-1, 1) for _, _, sign in config.metrics):
        raise ToolError("Each direction must be +1 or -1")
    cap, band = _finite(config.cap, "Cap"), _finite(config.band, "Band")
    if not 0 < band <= cap:
        raise ToolError("Require 0 < band <= cap")
    if (
        isinstance(config.minimum_metrics, bool)
        or not isinstance(config.minimum_metrics, int)
        or not 1 <= config.minimum_metrics <= len(names)
    ):
        raise ToolError("Minimum metrics must be an integer within the configured count")
    return set(names)


def weekly_score(
    week_means: Mapping[str, float | None],
    baseline_means: Mapping[str, float | None],
    baseline_daily_sds: Mapping[str, float | None],
    week: Window,
    baseline: Window,
    config: WeeklyScoreConfig = DEFAULT_WEEKLY_SCORE,
) -> Evidence:
    """Compute clipped personal changes and their available-weight mean.

    Missing summaries omit that metric; available weights are renormalized, with no class below
    the configured minimum. Invalid/nonfinite values and nonpositive SDs are errors, not a
    missing-data substitute. Callers must establish daily coverage before providing summaries;
    this function cannot verify it. Evidence.n counts metrics, not people or days.
    """
    names = _validate(config)
    for values in (week_means, baseline_means, baseline_daily_sds):
        if set(values) - names:
            raise ToolError("Unknown metric in weekly score inputs")
        for value in values.values():
            if value is not None:
                _finite(value, "Summary")
    if (week.end - week.start).days != 6 or (baseline.end - baseline.start).days != 27:
        raise ToolError("Require a 7-day week and 28-day baseline")
    if (week.start - baseline.end).days != 1:
        raise ToolError("Baseline must immediately precede the week")
    for sd in baseline_daily_sds.values():
        if sd is not None and sd <= 0:
            raise ToolError("Daily baseline SD must be positive")
    parts = {}
    for name, weight, sign in config.metrics:
        mean, usual, sd = (
            week_means.get(name),
            baseline_means.get(name),
            baseline_daily_sds.get(name),
        )
        if mean is None or usual is None or sd is None:
            continue
        z = _finite(sign * (float(mean) - float(usual)) / float(sd), "Standardized change")
        clipped = max(-config.cap, min(config.cap, z))
        parts[name] = {
            "z": z,
            "clipped_z": clipped,
            "weight": weight,
            "direction": sign,
            "week_mean": mean,
            "baseline_mean": usual,
            "baseline_daily_sd": sd,
        }
    available_weight = sum(part["weight"] for part in parts.values())
    sufficient = len(parts) >= config.minimum_metrics
    value = (
        sum(part["weight"] * part["clipped_z"] for part in parts.values()) / available_weight
        if sufficient
        else None
    )
    kind = None
    if value is not None:
        kind = "worse" if value <= -config.band else "better" if value >= config.band else "steady"
    return Evidence(
        tool="experimental_weekly_score",
        metrics=tuple(name for name, _, _ in config.metrics),
        windows=(baseline, week),
        n=len(parts),
        sufficient=sufficient,
        stats={
            "experimental": True,
            "calibrated": False,
            "denominator": "baseline_daily_sd",
            "weighted_change": value,
            "class": kind,
            "available_weight": available_weight,
            "minimum_metrics": config.minimum_metrics,
            "cap": config.cap,
            "band": config.band,
            "parts": parts,
            "missing_metrics": sorted(names - parts.keys()),
            "configured_weights": {name: weight for name, weight, _ in config.metrics},
        },
    )
