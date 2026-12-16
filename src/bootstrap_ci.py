"""Date-block bootstrap intervals for Gate C test macro-F1.

DISCLOSED EXCEPTION (authorised by Danial, 2026-12-11 ~02:05 PKT):
per-row test predictions were not saved during the original one-time
test evaluation, so they are regenerated here from the FROZEN saved
models solely for interval analysis. No tuning, no feature/hyperparameter/
threshold/split changes, no decisions changed based on results.
Regenerated point estimates are verified against reports/gate_c_test.json
before any interval is computed; mismatch aborts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from splits import assign_splits  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
N_REPLICATES = 2000
SEED = 42


def macro_f1(y_true, y_pred) -> float:
    return f1_score(y_true, y_pred, average="macro", labels=[0, 1, 2],
                    zero_division=0)


def date_block_bootstrap(df: pd.DataFrame, pred_cols: list[str],
                         n_replicates: int = N_REPLICATES,
                         seed: int = SEED) -> dict:
    """Resample unique dates with replacement; all rows of sampled dates
    included, duplicates multiply. Returns point estimates + 95% CIs
    for each model and pairwise differences."""
    rng = np.random.default_rng(seed)
    dates = df["date"].unique()
    by_date = {d: df[df["date"] == d] for d in dates}
    point = {c: macro_f1(df["label"], df[c]) for c in pred_cols}
    samples = {c: [] for c in pred_cols}
    for _ in range(n_replicates):
        chosen = rng.choice(dates, size=len(dates), replace=True)
        boot = pd.concat([by_date[d] for d in chosen], ignore_index=True)
        for c in pred_cols:
            samples[c].append(macro_f1(boot["label"], boot[c]))
    out = {"n_replicates": n_replicates, "seed": seed,
           "n_unique_dates": int(len(dates)), "models": {}, "differences": {}}
    for c in pred_cols:
        arr = np.array(samples[c])
        out["models"][c] = {
            "point_macro_f1": float(point[c]),
            "ci95_low": float(np.percentile(arr, 2.5)),
            "ci95_high": float(np.percentile(arr, 97.5)),
        }
    for i, a in enumerate(pred_cols):
        for b in pred_cols[i + 1:]:
            diff = np.array(samples[a]) - np.array(samples[b])
            out["differences"][f"{a}_minus_{b}"] = {
                "point": float(point[a] - point[b]),
                "ci95_low": float(np.percentile(diff, 2.5)),
                "ci95_high": float(np.percentile(diff, 97.5)),
                "includes_zero": bool(np.percentile(diff, 2.5) <= 0
                                      <= np.percentile(diff, 97.5)),
            }
    return out


def main() -> int:
    meta = json.loads((ROOT / "models/metadata.json").read_text())
    features = meta["features"]
    data = pd.read_csv(ROOT / "data/processed/dataset_valid.csv",
                       parse_dates=["date"])
    data, _ = assign_splits(data)
    test = data[data["split"] == "test"].copy()
    assert len(test) == meta["split_cutoffs"]["test"]["rows"], len(test)

    rf = joblib.load(ROOT / "models/random_forest.joblib")
    lr = joblib.load(ROOT / "models/logistic_regression.joblib")
    cut_a = meta["volatility_rule"]["cut_a"]
    cut_b = meta["volatility_rule"]["cut_b"]

    preds = pd.DataFrame({
        "date": test["date"].dt.strftime("%Y-%m-%d"),
        "ticker": test["ticker"],
        "label": test["label"].astype(int),
        "pred_random_forest": rf.predict(test[features]),
        "pred_logistic_regression": lr.predict(test[features]),
        "pred_volatility_rule": np.where(
            test["vol_20"] < cut_a, 0,
            np.where(test["vol_20"] < cut_b, 1, 2)),
        "pred_majority": meta["majority_class"],
    })
    preds.to_csv(ROOT / "data/processed/test_predictions.csv", index=False)

    # Verify regenerated point estimates match original test run exactly.
    original = json.loads((ROOT / "reports/gate_c_test.json").read_text())
    mapping = {"pred_random_forest": "random_forest",
               "pred_logistic_regression": "logistic_regression",
               "pred_volatility_rule": "volatility_baseline",
               "pred_majority": "majority_baseline"}
    verification = {}
    ok = True
    for col, key in mapping.items():
        f1 = macro_f1(preds["label"], preds[col])
        hp = precision_score(preds["label"], preds[col], labels=[2],
                             average="macro", zero_division=0)
        hr = recall_score(preds["label"], preds[col], labels=[2],
                          average="macro", zero_division=0)
        orig = original["models"][key]
        match = (abs(f1 - orig["macro_f1"]) < 1e-9
                 and abs(hp - orig["high_precision"]) < 1e-9
                 and abs(hr - orig["high_recall"]) < 1e-9)
        verification[key] = {"macro_f1": f1, "high_precision": hp,
                             "high_recall": hr, "matches_original": bool(match)}
        ok = ok and match
        print(key, f"macro_f1={f1:.6f} orig={orig['macro_f1']:.6f} match={match}")
    if not ok:
        print("MISMATCH: aborting, no intervals computed.")
        return 1

    boot_df = preds.copy()
    boot_df["date"] = pd.to_datetime(boot_df["date"])
    result = date_block_bootstrap(
        boot_df, ["pred_random_forest", "pred_logistic_regression",
                  "pred_volatility_rule"])
    result["verification"] = verification
    result["disclosure"] = (
        "Authorised exception 2026-12-11: per-row predictions regenerated "
        "from frozen models for interval analysis only; point estimates "
        "verified identical to original one-time test evaluation; no "
        "tuning or decisions changed.")
    (ROOT / "reports/bootstrap_ci.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
