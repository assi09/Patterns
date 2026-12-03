"""The load-label evaluation on TAWOS: Jev (jev-1.14.0) against a rules-only baseline.

Follows eval/load_label_plan_2026-12-02.md, frozen before this script was written. Ticket text
goes only to Jev, redacted; results hold counts, shares and metrics, never text or ids. Calls use
the experiment key FA_TYPESAFE_EVAL_API_KEY only. Each run stops at $1 and all runs at $5.

Run from the repository root with the throwaway container up:
  PYTHONPATH=backend:eval python eval/load_label_jev.py split
  PYTHONPATH=backend:eval python eval/load_label_jev.py handcheck        (local only, not saved)
  PYTHONPATH=backend:eval python eval/load_label_jev.py rules
  PYTHONPATH=backend:eval python eval/load_label_jev.py jev --name NAME --group G --analysis A \
      --wording W
  PYTHONPATH=backend:eval python eval/load_label_jev.py report
"""

import argparse
import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from itertools import product
from pathlib import Path

import httpx2
import numpy as np
from app.agent.jev import JevClient, JevError
from dotenv import dotenv_values
from load_label_data import (
    LABELS,
    digest,
    load,
    person_weeks,
    redact,
    rules_label,
    split,
    state,
    weighted_counts,
)
from tawos_audit import git

HERE = Path(__file__).parent
RESULTS = HERE / "results"
PLAN = "eval/load_label_plan_2026-12-02.md"
LEDGER = Path("data/tawos/jev_runs")  # git-ignored: raw answers per run, for resuming
MODEL = "jev-1.14.0"
RUN_CAP, TOTAL_CAP = 1.00, 5.00
WORKERS = 8
GRID = {"low": (0.5, 0.6, 0.7, 0.8), "high": (1.2, 1.4, 1.6, 1.8, 2.0), "bug": (0.5, 1.0)}
HEALTH = {  # from #310 (eval/results/health_rule_compare_2026-12-02.json)
    "A": {"fire": 0.1993, "catch": 0.947},
    "B": {"fire": 0.0481, "catch": 0.6755},
    "C": {"fire": 0.0103, "catch": 0.6291},
}

WORDINGS = {
    "v1": {
        "instructions": (
            "this_week lists the software tickets one person resolved this week; previous_4_weeks "
            "summarises the same person's four weeks before. Judge how much work this week's "
            "tickets were for this person compared with their own recent weeks, not with other "
            "people."
        ),
        "criteria": {
            "minimal": "clearly less work than this person's recent weeks",
            "normal": "about this person's usual amount of work",
            "heavy": "clearly more work than this person's recent weeks",
        },
    },
    "v2": {
        "instructions": (
            "this_week lists the software tickets one person resolved this week; previous_4_weeks "
            "summarises the same person's four weeks before. Estimate the total effort of this "
            "week's tickets from how many there are, their type and priority, and how large and "
            "complex their titles and descriptions suggest they are. Then compare it with this "
            "person's own recent weeks. About a quarter of a person's weeks are minimal, about "
            "half normal and about a quarter heavy."
        ),
        "criteria": {
            "minimal": "less total effort than this person usually completes in a week",
            "normal": "about the total effort this person usually completes in a week",
            "heavy": "more total effort than this person usually completes in a week",
        },
    },
    "v3": {
        "instructions": (
            "One person's resolved software tickets for this week are in this_week, and a summary "
            "of their previous four weeks is in previous_4_weeks. Effort depends on both the "
            "number of tickets and their size: a single large feature can outweigh several small "
            "fixes. Decide whether this week's total effort was low, typical or high for this "
            "person, judging only against their own recent weeks."
        ),
        "criteria": {
            "minimal": "low for this person: fewer or smaller tickets than their usual week",
            "normal": "typical for this person",
            "heavy": "high for this person: more or larger tickets than their usual week",
        },
    },
    "v4": {
        "instructions": (
            "this_week lists the software tickets one person resolved this week; previous_4_weeks "
            "summarises the same person's four weeks before, including weeks with no tickets. "
            "Weeks judged here always have at least two tickets, so having more tickets than the "
            "four-week average is common and is usually a normal week. Judge the week mainly by "
            "how large and complex the tickets look from their type, priority, titles and "
            "descriptions, compared with what this person usually resolves."
        ),
        "criteria": {
            "minimal": "smaller or simpler tickets than this person usually resolves in a week",
            "normal": "a typical week for this person",
            "heavy": "clearly larger or more complex work than this person's usual week",
        },
    },
    "v5": {
        "instructions": (
            "this_week lists the software tickets one person resolved this week; previous_4_weeks "
            "summarises the same person's four weeks before. Most weeks are normal for the "
            "person. Choose minimal when this week's tickets look like small fixes, chores or "
            "follow-ups, and heavy only when they include substantial features or several large "
            "pieces of work. Ticket count alone is weak evidence."
        ),
        "criteria": {
            "minimal": "mostly small, quick tickets: a light week for this person",
            "normal": "an ordinary mix of work for this person",
            "heavy": "substantial or several large pieces of work: a heavy week for this person",
        },
    },
}


def payload(item_state: dict, wording: str) -> dict:
    w = WORDINGS[wording]
    return {
        "state": item_state,
        "model": MODEL,
        "questions": {
            "load": {
                "type": "choice",
                "instructions": w["instructions"],
                "criteria": w["criteria"],
            }
        },
    }


# ---------- data ----------


def data(args):
    kept = load(args.container, args.database)
    analyses = {a: person_weeks(kept, a) for a in ("main", "secondary")}
    persons = {w.person: w.project for w in analyses["secondary"]}
    tuning, golden = split(persons)
    return kept, analyses, tuning, golden


def group_of(items, group: str, tuning: set, golden: set):
    if group == "tuning":
        return [w for w in items if w.person in tuning]
    if group == "golden":
        return [w for w in items if w.person in golden]
    if group == "dm":
        return [w for w in items if w.project == "DM"]
    if group == "not_dm":
        return [w for w in items if w.project != "DM"]
    raise SystemExit(f"Unknown group {group}")


def key(item) -> str:
    return f"{item.person}:{item.week}"


# ---------- metrics ----------


def metrics(truth: list[str], predicted: list[str]) -> dict:
    n = len(truth)
    matrix = {t: {p: 0 for p in LABELS} for t in LABELS}
    for t, p in zip(truth, predicted, strict=True):
        matrix[t][p] += 1
    f1s, recall = [], {}
    for label in LABELS:
        tp = matrix[label][label]
        actual = sum(matrix[label].values())
        said = sum(matrix[t][label] for t in LABELS)
        r = tp / actual if actual else 0.0
        p = tp / said if said else 0.0
        recall[label] = round(r, 4)
        f1s.append(2 * p * r / (p + r) if p + r else 0.0)
    agree = sum(matrix[label][label] for label in LABELS) / n
    expected = sum(
        sum(matrix[label].values()) * sum(matrix[t][label] for t in LABELS) for label in LABELS
    ) / (n * n)
    return {
        "n": n,
        "agreement": round(agree, 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "kappa": round((agree - expected) / (1 - expected), 4) if expected < 1 else None,
        "recall": recall,
        "confusion_truth_to_predicted": matrix,
        "predicted_shares": {
            label: round(sum(matrix[t][label] for t in LABELS) / n, 4) for label in LABELS
        },
    }


def reliability(probs: list[float], hits: list[bool], bins: int = 5) -> dict:
    edges = np.linspace(0, 1, bins + 1)
    rows, ece = [], 0.0
    p, h = np.array(probs), np.array(hits, dtype=float)
    for i in range(bins):
        inside = (p >= edges[i]) & ((p < edges[i + 1]) if i < bins - 1 else (p <= edges[i + 1]))
        if not inside.any():
            rows.append({"bin": f"{edges[i]:.1f}-{edges[i + 1]:.1f}", "n": 0})
            continue
        predicted, observed = float(p[inside].mean()), float(h[inside].mean())
        ece += inside.mean() * abs(predicted - observed)
        rows.append(
            {
                "bin": f"{edges[i]:.1f}-{edges[i + 1]:.1f}",
                "n": int(inside.sum()),
                "mean_predicted": round(predicted, 4),
                "observed": round(observed, 4),
            }
        )
    return {"bins": rows, "ece": round(float(ece), 4)}


# ---------- runs ----------


def spent() -> float:
    total = 0.0
    for path in LEDGER.glob("*.jsonl"):
        for line in path.read_text().splitlines():
            total += json.loads(line).get("cost", 0.0)
    return total


def run_jev(args):
    key_value = (dotenv_values(".env").get("FA_TYPESAFE_EVAL_API_KEY") or "").strip()
    if not key_value:
        raise SystemExit("FA_TYPESAFE_EVAL_API_KEY is not set in .env; the app key is not used.")
    if spent() >= TOTAL_CAP:
        raise SystemExit(f"The ${TOTAL_CAP:.2f} total cap is reached; nothing sent.")
    kept, analyses, tuning, golden = data(args)
    items = group_of(analyses[args.analysis], args.group, tuning, golden)
    if args.group == "golden" and args.wording != frozen_wording():
        raise SystemExit("Golden runs use only the wording frozen in load_label_wording.json.")
    LEDGER.mkdir(parents=True, exist_ok=True)
    path = LEDGER / f"{args.name}.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            done[row["key"]] = row
    client = JevClient(key_value, http=httpx2.Client(timeout=30.0), model=MODEL)
    lock = threading.Lock()
    cost = [sum(r.get("cost", 0.0) for r in done.values())]
    stop = threading.Event()
    todo = [w for w in items if key(w) not in done]
    print(f"{args.name}: {len(items)} weeks, {len(todo)} to send, ${cost[0]:.4f} spent so far")

    def one(item):
        if stop.is_set():
            return
        body_of = payload(state(kept, item), args.wording)
        for attempt in range(6):
            try:
                body, latency, call_cost = client.call(body_of)
                break
            except JevError as exc:
                if attempt == 5 or "rejected" in str(exc):
                    with lock:
                        print(f"  failed: {exc}")
                    return
                time.sleep(2**attempt)
        answer = body.get("answers", {}).get("load", {})
        row = {
            "key": key(item),
            "choice": answer.get("choice"),
            "probabilities": answer.get("probabilities"),
            "confidence": answer.get("confidence"),
            "input_tokens": (body.get("usage") or {}).get("input_tokens"),
            "cost": call_cost,
            "latency": round(latency, 3),
            "model": body.get("model"),
        }
        with lock:
            with path.open("a") as f:
                f.write(json.dumps(row) + "\n")
            cost[0] += call_cost
            if cost[0] >= RUN_CAP or spent() >= TOTAL_CAP:
                stop.set()

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(one, todo))
    meta = {
        "name": args.name,
        "group": args.group,
        "analysis": args.analysis,
        "wording": args.wording,
        "model": MODEL,
        "weeks": len(items),
        "stopped_by_cap": stop.is_set(),
    }
    (LEDGER / f"{args.name}.meta.json").write_text(json.dumps(meta) + "\n")
    print(f"{args.name}: done, ${cost[0]:.4f}; all runs ${spent():.4f}; capped={stop.is_set()}")


def answers(name: str) -> dict:
    path = LEDGER / f"{name}.jsonl"
    return {json.loads(line)["key"]: json.loads(line) for line in path.read_text().splitlines()}


def frozen_wording() -> str | None:
    path = RESULTS / "load_label_wording_2026-12-02.json"
    return json.loads(path.read_text())["wording"] if path.exists() else None


def score_run(name: str, items) -> dict:
    got = answers(name)
    scored = [(w, got[key(w)]) for w in items if key(w) in got and got[key(w)]["choice"] in LABELS]
    truth = [w.label for w, _ in scored]
    out = metrics(truth, [a["choice"] for _, a in scored])
    out["answered"] = len(scored)
    out["of"] = len(items)
    out["cost"] = round(sum(a.get("cost", 0.0) for a in got.values()), 6)
    out["input_tokens"] = int(sum(a.get("input_tokens") or 0 for a in got.values()))
    top = [max(a["probabilities"].values()) for _, a in scored]
    out["calibration_top_choice"] = reliability(top, [a["choice"] == w.label for w, a in scored])
    for label in ("heavy", "minimal"):
        out[f"calibration_p_{label}"] = reliability(
            [a["probabilities"].get(label, 0.0) for _, a in scored],
            [w.label == label for w, _ in scored],
        )
    return out


def consistency(names: list[str]) -> dict:
    runs = [answers(n) for n in names]
    keys = set.intersection(*(set(r) for r in runs))
    same = sum(len({r[k]["choice"] for r in runs}) == 1 for k in keys)
    first = runs[0]
    diffs = [
        abs(r[k]["probabilities"][label] - first[k]["probabilities"][label])
        for r in runs[1:]
        for k in keys
        for label in LABELS
    ]
    return {
        "runs": names,
        "weeks_in_all": len(keys),
        "identical_choice_share": round(same / len(keys), 4) if keys else None,
        "mean_abs_probability_change": round(float(np.mean(diffs)), 6) if diffs else None,
    }


def tune_rules(kept, items) -> dict:
    counts = {b: [weighted_counts(kept, w, b) for w in items] for b in GRID["bug"]}
    best = None
    for low, high, bug in product(GRID["low"], GRID["high"], GRID["bug"]):
        predicted = [rules_label(now, usual, low, high) for now, usual in counts[bug]]
        f1 = metrics([w.label for w in items], predicted)["macro_f1"]
        if best is None or f1 > best[0]:
            best = (f1, {"low": low, "high": high, "bug": bug})
    return {"tuning_macro_f1": best[0], **best[1]}


def rules_predict(kept, items, params) -> list[str]:
    return [
        rules_label(*weighted_counts(kept, w, params["bug"]), params["low"], params["high"])
        for w in items
    ]


# ---------- commands ----------


def cmd_split(args):
    _, analyses, tuning, golden = data(args)
    out = {
        "ran": date.today().isoformat(),
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", Path(PLAN).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "seed": 20261202,
        "rule": "persons of the secondary analysis, by project, shuffled; 40% tuning, 60% golden; "
        "one-person projects all golden. The main analysis uses the same assignment.",
        "persons": {"tuning": len(tuning), "golden": len(golden)},
        "golden_sha256_of_sorted_ids": digest(golden),
        "person_weeks": {
            a: {
                "tuning": sum(w.person in tuning for w in items),
                "golden": sum(w.person in golden for w in items),
                "labels": dict(Counter(w.label for w in items)),
            }
            for a, items in analyses.items()
        },
        "dm_check": {
            "dm_person_weeks_main": sum(w.project == "DM" for w in analyses["main"]),
        },
    }
    path = RESULTS / "load_label_split_2026-12-02.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def cmd_handcheck(args):
    """Prints 20 golden main weeks locally (never saved): ticket points, sum, the person's
    percentiles and the label, to check the label follows the rule."""
    _, analyses, _, golden = data(args)
    items = [w for w in analyses["main"] if w.person in golden]
    by_person = {}
    for w in analyses["main"]:
        by_person.setdefault(w.person, []).append(w.points)
    import random

    for n, w in enumerate(random.Random(20261202).sample(items, 20), 1):
        low, high = np.percentile(by_person[w.person], [25, 75])
        tickets = sorted(w.tickets.points.tolist())
        expected = "heavy" if w.points > high else "minimal" if w.points < low else "normal"
        print(
            f"{n:2d}. tickets {tickets} sum {w.points:g} | person p25 {low:g} p75 {high:g} "
            f"({len(by_person[w.person])} weeks) | label {w.label} | rule says {expected}"
        )
    sample = [
        redact(t)
        for t in (
            "Ping @john.doe and mail a.b@example.com",
            "see <USER> at https://x.org/a DM-123 [~jdoe]",
        )
    ]
    print("redaction on made-up text:", sample)
    assert "@" not in "".join(sample) and "http" not in "".join(sample)
    assert "DM-123" not in "".join(sample) and "USER" not in "".join(sample)


def cmd_rules(args):
    kept, analyses, tuning, golden = data(args)
    out = {}
    for analysis, items in analyses.items():
        train = [w for w in items if w.person in tuning]
        out[analysis] = tune_rules(kept, train)
    train_dm = [w for w in analyses["main"] if w.project != "DM"]
    out["dm_check"] = tune_rules(kept, train_dm)
    path = RESULTS / "load_label_rules_2026-12-02.json"
    path.write_text(json.dumps({"grid": GRID, "chosen_on_tuning_only": out}, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def cmd_tuning_score(args):
    _, analyses, tuning, golden = data(args)
    items = group_of(analyses[args.analysis], "tuning", tuning, golden)
    print(json.dumps({n: score_run(n, items) for n in args.names}, indent=1))


def cmd_report(args):
    kept, analyses, tuning, golden = data(args)
    rules = json.loads((RESULTS / "load_label_rules_2026-12-02.json").read_text())
    params = rules["chosen_on_tuning_only"]
    wording = json.loads((RESULTS / "load_label_wording_2026-12-02.json").read_text())
    out = {
        "ran": date.today().isoformat(),
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", Path(PLAN).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "model": MODEL,
        "wording": wording["wording"],
        "targets": {"macro_f1_margin_over_rules": 0.05, "minimal_recall": 0.60},
        "analyses": {},
    }
    for analysis, prefix in (("main", "golden_main"), ("secondary", "golden_secondary")):
        items = group_of(analyses[analysis], "golden", tuning, golden)
        jev = score_run(f"{prefix}_1", items)
        rule = metrics([w.label for w in items], rules_predict(kept, items, params[analysis]))
        heavy_people = heavy_group(analyses[analysis], golden)
        group = [w for w in items if w.person in heavy_people and w.label == "normal"]
        got = answers(f"{prefix}_1")
        rule_group = rules_predict(kept, group, params[analysis])
        margin = jev["macro_f1"] - rule["macro_f1"]
        out["analyses"][analysis] = {
            "jev": jev,
            "rules_only": {**rule, "params": params[analysis]},
            "macro_f1_margin": round(margin, 4),
            "meets_margin": margin >= 0.05,
            "meets_minimal_recall": jev["recall"]["minimal"] >= 0.60,
            "targets_apply": analysis == "main",
            "consistency": consistency([f"{prefix}_{i}" for i in (1, 2, 3)]),
            "every_week_heavy_persons": {
                "persons": len(heavy_people),
                "truth_normal_weeks": len(group),
                "jev_says_normal": round(
                    np.mean([got[key(w)]["choice"] == "normal" for w in group if key(w) in got]), 4
                )
                if group
                else None,
                "rules_say_normal": round(np.mean([p == "normal" for p in rule_group]), 4)
                if group
                else None,
            },
            "combined_with_health": combined(jev, rule),
        }
    dm_items = group_of(analyses["main"], "dm", tuning, golden)
    out["dm_check"] = {
        "jev": score_run("dm_check", dm_items),
        "rules_only": metrics(
            [w.label for w in dm_items], rules_predict(kept, dm_items, params["dm_check"])
        ),
        "note": "DM persons in the main tuning group also shaped the wording",
    }
    out["all_runs"] = runs_list()
    out["total_cost"] = round(spent(), 6)
    path = RESULTS / "load_label_jev_2026-12-02.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def heavy_group(items, golden) -> set:
    per = {}
    for w in items:
        if w.person in golden:
            per.setdefault(w.person, []).append(len(w.tickets))
    medians = {p: float(np.median(v)) for p, v in per.items()}
    cut = np.percentile(list(medians.values()), 75)
    return {p for p, m in medians.items() if m > cut}


def combined(jev: dict, rule: dict) -> dict:
    """Independence assumed: P(decrease shown | load truly minimal) and P(decrease missed |
    health truly dropped and load not minimal), per health version, for each load model."""
    out = {}
    for model, m in (("jev", jev), ("rules_only", rule)):
        c = m["confusion_truth_to_predicted"]
        minimal_total = sum(c["minimal"].values())
        not_min_total = sum(sum(c[t].values()) for t in ("normal", "heavy"))
        p_not_min_given_min = 1 - c["minimal"]["minimal"] / minimal_total if minimal_total else None
        p_not_min_given_not = (
            sum(c[t]["normal"] + c[t]["heavy"] for t in ("normal", "heavy")) / not_min_total
            if not_min_total
            else None
        )
        out[model] = {
            v: {
                "decrease_shown_when_load_minimal": round(h["fire"] * p_not_min_given_min, 4),
                "decrease_missed_when_due": round(1 - h["catch"] * p_not_min_given_not, 4),
            }
            for v, h in HEALTH.items()
        }
    return out


def runs_list() -> list:
    rows = []
    for meta in sorted(LEDGER.glob("*.meta.json")):
        m = json.loads(meta.read_text())
        got = answers(m["name"])
        m["calls"] = len(got)
        m["cost"] = round(sum(a.get("cost", 0.0) for a in got.values()), 6)
        rows.append(m)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("split", "handcheck", "rules", "jev", "tuning", "report")
    )
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    parser.add_argument("--name")
    parser.add_argument("--group", default="tuning")
    parser.add_argument("--analysis", default="main")
    parser.add_argument("--wording", default="v1")
    parser.add_argument("--names", nargs="*", default=[])
    args = parser.parse_args()
    {
        "split": cmd_split,
        "handcheck": cmd_handcheck,
        "rules": cmd_rules,
        "jev": run_jev,
        "tuning": cmd_tuning_score,
        "report": cmd_report,
    }[args.command](args)


if __name__ == "__main__":
    main()
