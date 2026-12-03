"""A local classifier for the load label (bge-small embeddings, logistic regression), and the
owner's keep-or-drop decision across rules-only, Jev and the classifier.

Follows eval/load_label_classifier_plan_2026-12-02.md, frozen before this script was written.
Nothing leaves the machine: the encoder runs locally. Results hold metrics only.

Run from the repository root, container up, in the separate evaluation environment:
  PYTHONPATH=backend:eval data/evalenv/bin/python eval/load_label_classifier.py
"""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
from load_label_data import (
    DESCRIPTION_CHARS,
    LABELS,
    MAX_TICKETS,
    baseline,
    load,
    person_weeks,
    redact,
    split,
)
from load_label_jev import answers, key, metrics, rules_predict
from sentence_transformers import SentenceTransformer
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from tawos_audit import git

HERE = Path(__file__).parent
RESULTS = HERE / "results"
PLAN = "eval/load_label_classifier_plan_2026-12-02.md"
ENCODER = "BAAI/bge-small-en-v1.5"
SEED = 20261202
C_GRID = (0.01, 0.1, 1.0, 10.0)
MARGIN, MINIMAL_RECALL = 0.05, 0.60
JEV_RUNS = {"main": "golden_main_1", "secondary": "golden_secondary_1", "dm_check": "dm_check"}


def as_text(rows) -> str:
    latest = rows.sort_values(["resolved", "issue"], ascending=False).head(MAX_TICKETS)
    return "\n".join(
        f"{r.type or 'unknown'} | {r.priority or 'unknown'} | {redact(r.title)} | "
        f"{redact(r.text)[:DESCRIPTION_CHARS]}"
        for r in latest.itertuples()
    )


def numeric(item, rows) -> list[float]:
    per_week = [float((rows.week == item.week - k).sum()) for k in range(4, 0, -1)]
    now = item.tickets

    def bug_share(frame) -> float:
        return float((frame.type.str.lower() == "bug").mean()) if len(frame) else 0.0

    def mean_len(series) -> float:
        return float(series.str.len().mean()) if len(series) else 0.0

    return [
        float(len(now)),
        *per_week,
        float(np.mean(per_week)),
        float(sum(n == 0 for n in per_week)),
        bug_share(now),
        bug_share(rows),
        mean_len(now.title),
        mean_len(now.text),
        mean_len(rows.title),
        mean_len(rows.text),
    ]


def features(kept, items, encoder, cache: dict) -> np.ndarray:
    texts, nums = [], []
    for w in items:
        rows = baseline(kept, w.person, w.week)
        texts.append((as_text(w.tickets), as_text(rows) if len(rows) else ""))
        nums.append(numeric(w, rows))
    missing = sorted({t for pair in texts for t in pair if t and t not in cache})
    if missing:
        vectors = encoder.encode(missing, batch_size=64, normalize_embeddings=True)
        cache.update(zip(missing, vectors, strict=True))
    zero = np.zeros(encoder.get_sentence_embedding_dimension())
    rows = []
    for (now, before), num in zip(texts, nums, strict=True):
        a = cache[now] if now else zero
        b = cache[before] if before else zero
        rows.append(np.concatenate([a, b, a - b, num]))
    return np.array(rows)


def model(c: float, n_numeric: int, width: int) -> Pipeline:
    scale = ColumnTransformer(
        [("num", StandardScaler(), list(range(width - n_numeric, width)))],
        remainder="passthrough",
    )
    classifier = LogisticRegression(C=c, class_weight="balanced", max_iter=2000, random_state=SEED)
    return Pipeline([("scale", scale), ("lr", classifier)])


def fit(x, y, groups, n_numeric) -> tuple[Pipeline, dict]:
    folds = GroupKFold(n_splits=5)
    scores = {}
    for c in C_GRID:
        f1s = []
        for train, test in folds.split(x, y, groups):
            m = model(c, n_numeric, x.shape[1]).fit(x[train], y[train])
            f1s.append(f1_score(y[test], m.predict(x[test]), average="macro"))
        scores[c] = float(np.mean(f1s))
    best = max(C_GRID, key=lambda c: scores[c])
    return model(best, n_numeric, x.shape[1]).fit(x, y), {
        "chosen_C": best,
        "cv_macro_f1_by_C": {str(c): round(s, 4) for c, s in scores.items()},
    }


def jev_metrics(name: str, items) -> dict | None:
    try:
        got = answers(name)
    except FileNotFoundError:
        return None
    scored = [(w, got[key(w)]["choice"]) for w in items if key(w) in got]
    scored = [(w, c) for w, c in scored if c in LABELS]
    out = metrics([w.label for w, _ in scored], [c for _, c in scored])
    out["answered"], out["of"] = len(scored), len(items)
    return out


def passes(m: dict, rules: dict) -> dict:
    margin = m["macro_f1"] - rules["macro_f1"]
    return {
        "macro_f1_margin": round(margin, 4),
        "meets_margin": margin >= MARGIN,
        "meets_minimal_recall": m["recall"]["minimal"] >= MINIMAL_RECALL,
        "passes": margin >= MARGIN and m["recall"]["minimal"] >= MINIMAL_RECALL,
    }


def decide(rules: dict, jev: dict, clf: dict) -> dict:
    passing = [name for name, p in (("classifier", clf), ("jev", jev)) if p["passes"]]
    if passing:
        outcome, choice = 1, passing[0]  # the classifier is simpler than an outside API
    elif rules["recall"]["minimal"] >= MINIMAL_RECALL:
        outcome, choice = 2, "rules_only"
    else:
        outcome, choice = 3, "drop the load part"
    return {"outcome": outcome, "use": choice, "passing_models": passing}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    args = parser.parse_args()

    kept = load(args.container, args.database)
    analyses = {a: person_weeks(kept, a) for a in ("main", "secondary")}
    tuning, golden = split({w.person: w.project for w in analyses["secondary"]})
    rules_params = json.loads((RESULTS / "load_label_rules_2026-12-02.json").read_text())[
        "chosen_on_tuning_only"
    ]
    encoder = SentenceTransformer(ENCODER, device="cpu")
    cache: dict = {}
    n_numeric = 13  # numeric() returns 13 values

    setups = {
        "main": ("main", lambda w: w.person in tuning, lambda w: w.person in golden),
        "secondary": ("secondary", lambda w: w.person in tuning, lambda w: w.person in golden),
        "dm_check": ("main", lambda w: w.project != "DM", lambda w: w.project == "DM"),
    }
    out = {
        "ran": date.today().isoformat(),
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", Path(PLAN).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "load_label_classifier.py")
        ),
        "encoder": ENCODER,
        "targets": {"macro_f1_margin_over_rules": MARGIN, "minimal_recall": MINIMAL_RECALL},
        "analyses": {},
    }
    for name, (analysis, is_train, is_test) in setups.items():
        items = analyses[analysis]
        train = [w for w in items if is_train(w)]
        test = [w for w in items if is_test(w)]
        x_train = features(kept, train, encoder, cache)
        y_train = np.array([w.label for w in train])
        groups = np.array([w.person for w in train])
        clf, tuning_info = fit(x_train, y_train, groups, n_numeric)
        x_test = features(kept, test, encoder, cache)
        first, second = clf.predict(x_test), clf.predict(x_test)
        truth = [w.label for w in test]
        clf_m = metrics(truth, list(first))
        clf_m["repeat_identical_share"] = float(np.mean(first == second))
        rules_m = metrics(truth, rules_predict(kept, test, rules_params[name]))
        jev_m = jev_metrics(JEV_RUNS[name], test)
        block = {
            "train_weeks": len(train),
            "test_weeks": len(test),
            "rules_only": rules_m,
            "jev": jev_m,
            "classifier": {**clf_m, **tuning_info},
            "classifier_vs_rules": passes(clf_m, rules_m),
            "jev_vs_rules": passes(jev_m, rules_m) if jev_m else None,
        }
        if name == "main":
            block["decision"] = decide(rules_m, block["jev_vs_rules"], block["classifier_vs_rules"])
        out["analyses"][name] = block
    out["decision_main"] = out["analyses"]["main"]["decision"]
    path = RESULTS / "load_label_decision_2026-12-02.json"
    path.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out["decision_main"], indent=1))


if __name__ == "__main__":
    main()
