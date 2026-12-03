"""Worked design examples use made-up means and daily SDs, not measured participant data."""

from dataclasses import replace
from datetime import date

import pytest

from app.analysis.evidence import ToolError, Window
from app.analysis.weekly_score import DEFAULT_WEEKLY_SCORE, weekly_score

WEEK = Window(start=date(2026, 11, 23), end=date(2026, 11, 29))
BASELINE = Window(start=date(2026, 10, 26), end=date(2026, 11, 22))
NAMES = ("hrv_ms", "resting_hr", "sleep_minutes", "respiratory_rate", "steps")
USUAL = dict(zip(NAMES, (45, 58, 420, 15, 8000), strict=True))
SDS = dict(zip(NAMES, (6, 2, 30, 0.5, 1500), strict=True))


def score(means=None, usual=None, sds=None, config=DEFAULT_WEEKLY_SCORE):
    return weekly_score(
        USUAL if means is None else means,
        USUAL if usual is None else usual,
        SDS if sds is None else sds,
        WEEK,
        BASELINE,
        config,
    )


@pytest.mark.parametrize(
    ("case", "values", "expected", "kind"),
    [
        ("A", (38, 61, 378, 15.4, 8200), -137 / 120, "worse"),
        ("B", (46, 58, 426, 15, 7800), 13 / 150, "steady"),
        ("C", (52, 56, 444, 14.8, 8500), 131 / 150, "better"),
        ("D", (41, 58, 438, 15, 8000), -1 / 20, "steady"),
        ("E", (45, 58, 360, 15, 8000), -1 / 2, "worse"),
        ("F", (45, 58, 420, 15, 4000), -1 / 5, "steady"),
        ("G", (39, 62, 420, 15, 8000), -4 / 5, "worse"),
    ],
)
def test_worked_examples(case, values, expected, kind):
    evidence = score(dict(zip(NAMES, values, strict=True)))
    assert evidence.sufficient and evidence.n == 5
    assert evidence.stats["weighted_change"] == pytest.approx(expected, abs=1e-12), case
    assert evidence.stats["class"] == kind
    assert evidence.stats["experimental"] and not evidence.stats["calibrated"]


@pytest.mark.parametrize(
    ("sleep", "value", "kind"),
    [
        (360, -0.5, "worse"),
        (480, 0.5, "better"),
        (360.00001, -0.4999999166667, "steady"),
        (479.99999, 0.4999999166667, "steady"),
    ],
)
def test_sleep_only_exact_and_near_boundaries(sleep, value, kind):
    found = score({**USUAL, "sleep_minutes": sleep}).stats
    assert found["weighted_change"] == pytest.approx(value)
    assert found["class"] == kind


def test_clipping_and_directions_bound_extreme_inputs():
    means = {n: USUAL[n] + sign * 100 * SDS[n] for n, _, sign in DEFAULT_WEEKLY_SCORE.metrics}
    found = score(means).stats
    assert found["weighted_change"] == pytest.approx(2)
    assert all(p["clipped_z"] == 2 for p in found["parts"].values())
    assert found["class"] == "better"
    means = {n: 2 * USUAL[n] - v for n, v in means.items()}
    assert score(means).stats["weighted_change"] == pytest.approx(-2)


def test_missing_metrics_renormalize_and_too_few_withhold_the_class():
    means = {n: USUAL[n] for n in NAMES[:3]}
    means["sleep_minutes"] -= 60
    found = score(means)
    assert found.sufficient and found.n == 3
    assert found.stats["weighted_change"] == pytest.approx(-0.5 / 0.8)
    assert found.stats["missing_metrics"] == ["respiratory_rate", "steps"]
    for means in ({}, {"hrv_ms": 45}, {"hrv_ms": 45, "resting_hr": 58}):
        found = score(means)
        assert not found.sufficient
        assert found.stats["weighted_change"] is None and found.stats["class"] is None
    assert score({**USUAL, "hrv_ms": None}).n == 4


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf"), True, "6"])
def test_bad_sd_is_an_error_even_when_its_week_is_missing(bad):
    with pytest.raises(ToolError):
        score({}, sds={**SDS, "hrv_ms": bad})


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "45"])
def test_invalid_means_are_not_treated_as_missing(bad):
    with pytest.raises(ToolError):
        score({**USUAL, "hrv_ms": bad})
    with pytest.raises(ToolError):
        score(usual={**USUAL, "hrv_ms": bad})


@pytest.mark.parametrize(
    "config",
    [
        replace(DEFAULT_WEEKLY_SCORE, cap=0),
        replace(DEFAULT_WEEKLY_SCORE, cap=float("inf")),
        replace(DEFAULT_WEEKLY_SCORE, band=0),
        replace(DEFAULT_WEEKLY_SCORE, band=3),
        replace(DEFAULT_WEEKLY_SCORE, minimum_metrics=0),
        replace(DEFAULT_WEEKLY_SCORE, minimum_metrics=6),
        replace(DEFAULT_WEEKLY_SCORE, minimum_metrics=True),
        replace(DEFAULT_WEEKLY_SCORE, metrics=(("hrv_ms", 1, 0),)),
        replace(DEFAULT_WEEKLY_SCORE, metrics=(("hrv_ms", 0.8, 1),)),
        replace(DEFAULT_WEEKLY_SCORE, metrics=(("hrv_ms", -1, 1),)),
        replace(DEFAULT_WEEKLY_SCORE, metrics=(("hrv_ms", 0.5, 1), ("hrv_ms", 0.5, 1))),
        replace(DEFAULT_WEEKLY_SCORE, metrics=()),
    ],
)
def test_invalid_configuration(config):
    with pytest.raises(ToolError):
        score(config=config)


def test_unknown_metric_and_wrong_windows_are_errors():
    with pytest.raises(ToolError, match="Unknown metric"):
        score({**USUAL, "sleep_hours": 7})
    with pytest.raises(ToolError, match="7-day"):
        weekly_score(USUAL, USUAL, SDS, BASELINE, BASELINE)
    with pytest.raises(ToolError, match="immediately"):
        weekly_score(USUAL, USUAL, SDS, WEEK, Window(start=date(2026, 9, 1), end=date(2026, 9, 28)))


def test_overflow_and_malformed_metric_config_raise_tool_error():
    with pytest.raises(ToolError, match="finite"):
        score({**USUAL, "hrv_ms": 1e308}, usual={**USUAL, "hrv_ms": -1e308})
    with pytest.raises(ToolError, match="name, weight"):
        score(config=replace(DEFAULT_WEEKLY_SCORE, metrics=(("hrv_ms", 1),)))


@pytest.mark.parametrize("metric,weight,sign", DEFAULT_WEEKLY_SCORE.metrics)
def test_changes_are_monotone_in_the_configured_direction(metric, weight, sign):
    values = [
        score({**USUAL, metric: USUAL[metric] + sign * step * SDS[metric]}).stats["weighted_change"]
        for step in (-3, -2, -1, 0, 1, 2, 3)
    ]
    assert values == sorted(values)
    assert values[0] == pytest.approx(-2 * weight)
    assert values[-1] == pytest.approx(2 * weight)


def test_custom_config_controls_weights_cap_and_band_without_mutating_inputs():
    config = replace(
        DEFAULT_WEEKLY_SCORE,
        metrics=tuple((n, 0.2, s) for n, _, s in DEFAULT_WEEKLY_SCORE.metrics),
        cap=1,
        band=0.1,
    )
    values = {**USUAL, "sleep_minutes": 360}
    original = dict(values)
    found = score(values, config=config)
    assert found.stats["weighted_change"] == pytest.approx(-0.2)
    assert found.stats["class"] == "worse" and values == original
