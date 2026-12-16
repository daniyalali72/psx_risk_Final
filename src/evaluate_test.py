"""Gate C — evaluate the frozen models on the test set, exactly once.

Loads saved models + metadata, reconstructs the splits deterministically,
and writes reports/gate_c_test.json. Refuses to run if that file already
exists (use --force only for a disclosed bug-fix re-run).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, recall_score

from metrics import evaluate
from splits import assign_splits
from train import FEATURES, vol_rule_predict

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports/gate_c_test.json"


def main() -> None:
    if OUT.exists() and "--force" not in sys.argv:
        raise SystemExit(f"{OUT} already exists: test set already evaluated. "
                         "Re-running requires --force and disclosure.")
    metadata = json.loads((ROOT / "models/metadata.json").read_text())
    assert metadata["features"] == FEATURES
    lr = joblib.load(ROOT / "models/logistic_regression.joblib")
    rf = joblib.load(ROOT / "models/random_forest.joblib")

    df = pd.read_csv(ROOT / "data/processed/dataset_valid.csv", parse_dates=["date"])
    df, _ = assign_splits(df)
    te = df[df.split == "test"].copy()
    X, y = te[FEATURES], te["label"].to_numpy()
    rule = metadata["volatility_rule"]

    results = {
        "test_rows": int(len(te)),
        "test_first_date": te["date"].min().strftime("%Y-%m-%d"),
        "test_last_date": te["date"].max().strftime("%Y-%m-%d"),
        "models": {
            "majority_baseline": evaluate(
                y, np.full(len(y), metadata["majority_class"])),
            "volatility_baseline": evaluate(
                y, vol_rule_predict(te["vol_20"], rule["cut_a"], rule["cut_b"])),
            "logistic_regression": evaluate(y, lr.predict(X), lr.predict_proba(X)),
            "random_forest": evaluate(y, rf.predict(X), rf.predict_proba(X)),
        },
        "per_ticker": {},
    }
    te["lr_pred"] = lr.predict(X)
    te["rf_pred"] = rf.predict(X)
    for ticker, sub in te.groupby("ticker"):
        row = {"n": int(len(sub)),
               "high_prevalence": float((sub.label == 2).mean())}
        for name, col in (("logistic_regression", "lr_pred"),
                          ("random_forest", "rf_pred")):
            row[name] = {
                "macro_f1": float(f1_score(sub.label, sub[col],
                                           average="macro", zero_division=0)),
                "high_recall": float(recall_score(sub.label, sub[col], labels=[2],
                                                  average="macro", zero_division=0)),
            }
        results["per_ticker"][ticker] = row
    OUT.write_text(json.dumps(results, indent=2))
    print(json.dumps({k: v["macro_f1"] for k, v in results["models"].items()},
                     indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
