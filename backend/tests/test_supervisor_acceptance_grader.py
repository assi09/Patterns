"""Correct numbers must not compensate for an unsupported supervisor conclusion."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "supervisor_acceptance", Path(__file__).parents[2] / "eval/supervisor_acceptance.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
summarize = module.summarize
CASES = [{"id": "one", "acceptance": ["ANS-02", "ANS-04"]}]


def review(status="met", outcome="answered"):
    return [
        {
            "id": "one",
            "outcome": outcome,
            "requirements": {
                "ANS-02": {"status": "met", "reason": "Figure matches evidence."},
                "ANS-04": {"status": status, "reason": "Conclusion compared with method."},
            },
        }
    ]


@pytest.mark.parametrize("status", ["not_met", "not_assessable"])
def test_wrong_or_unassessed_inference_cannot_be_offset_by_correct_figures(status):
    assert summarize(CASES, review(status))["acceptable_handling"] == 0
    assert summarize(CASES, review())["acceptable_handling"] == 1


def test_partial_answer_is_separate_from_completion():
    result = summarize(CASES, review(outcome="partial"))
    assert result["acceptable_handling"] == 0 and result["outcomes"] == {"partial": 1}


def test_missing_duplicate_or_incomplete_review_is_rejected():
    for verdicts in [[], review() * 2]:
        with pytest.raises(ValueError):
            summarize(CASES, verdicts)
    incomplete = review()
    del incomplete[0]["requirements"]["ANS-04"]
    with pytest.raises(ValueError):
        summarize(CASES, incomplete)


def test_blank_reason_is_not_evidence():
    verdicts = review()
    verdicts[0]["requirements"]["ANS-04"]["reason"] = " "
    with pytest.raises(ValueError):
        summarize(CASES, verdicts)
