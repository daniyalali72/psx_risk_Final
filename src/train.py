"""Gate C — train/tune on train+validation only. Test is never touched here.

Hyperparameters are chosen by validation macro-F1 only, then everything is
frozen: models + metadata are saved, validation results written to
reports/gate_c_validation.json. Test evaluation lives in evaluate_test.py.
"""
from __future__ import annotations

import itertools
import json
import warnings
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import RANDOM_SEED
from metrics import evaluate
from splits import EMBARGO_SESSIONS, assign_splits, split_summary

ROOT = Path(__file__).resolve().parent.parent
FEATURES = ["ret_1d", "ret_5d", "ret_10d", "ret_20d", "vol_5", "vol_10",
            "vol_20", "drawdown_20", "drawdown_60", "close_sma5",
            "close_sma20", "close_sma50", "rsi_14", "volume_ratio_20",
            "volume_change_5", "mkt_ret_1d", "mkt_vol_20"]


def vol_rule_predict(vol: pd.Series, a: float, b: float) -> np.ndarray:
    return np.where(vol < a, 0, np.where(vol < b, 1, 2))


def main() -> None:
    df = pd.read_csv(ROOT / "data/processed/dataset_valid.csv", parse_dates=["date"])
    df, parts = assign_splits(df)
    summary = split_summary(df)
    print(json.dumps(summary, indent=2))
    tr = df[df.split == "train"]; va = df[df.split == "validation"]
    Xtr, ytr = tr[FEATURES], tr["label"].to_numpy()
    Xva, yva = va[FEATURES], va["label"].to_numpy()

    results: dict = {"splits": summary, "validation": {}}

    # --- Baseline 1: majority class of train ---
    majority = int(pd.Series(ytr).mode()[0])
    results["validation"]["majority_baseline"] = evaluate(
        yva, np.full(len(yva), majority))
    results["majority_class"] = majority

    # --- Baseline 2: volatility rule, cut points from train quantiles,
    #     chosen by validation macro-F1 (never test) ---
    quantiles = np.percentile(tr["vol_20"], np.arange(5, 100, 5))
    best = None
    for a, b in itertools.combinations(sorted(set(quantiles)), 2):
        score = f1_score(yva, vol_rule_predict(va["vol_20"], a, b),
                         average="macro", zero_division=0)
        if best is None or score > best[0]:
            best = (score, float(a), float(b))
    _, vol_a, vol_b = best
    # PR-AUC: vol_20 as a monotone risk score is only meaningful for
    # High-vs-rest; for Low/Medium one-vs-rest it is not a sensible score,
    # so the rule reports n/a for PR-AUC (documented in the report).
    results["validation"]["volatility_baseline"] = evaluate(
        yva, vol_rule_predict(va["vol_20"], vol_a, vol_b))
    results["volatility_rule"] = {"feature": "vol_20", "cut_a": vol_a, "cut_b": vol_b,
                                  "chosen_by": "validation macro-F1 over train-quantile grid"}

    # --- Logistic Regression: scaler on train only, tune C on validation ---
    lr_grid = {}
    for C in [0.001, 0.01, 0.1, 1, 10, 100]:
        pipe = Pipeline([("scaler", StandardScaler()),
                         ("lr", LogisticRegression(C=C, class_weight="balanced",
                                                   max_iter=2000,
                                                   random_state=RANDOM_SEED))])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            pipe.fit(Xtr, ytr)
        converged = not any("ConvergenceWarning" in str(w.category.__name__)
                            for w in caught)
        score = f1_score(yva, pipe.predict(Xva), average="macro")
        lr_grid[str(C)] = {"validation_macro_f1": float(score),
                           "converged": bool(converged),
                           "n_iter": int(pipe.named_steps["lr"].n_iter_[0])}
        print(f"LR C={C}: val macro-F1={score:.4f} converged={converged}")
    best_C = float(max(lr_grid, key=lambda c: lr_grid[c]["validation_macro_f1"]))
    lr = Pipeline([("scaler", StandardScaler()),
                   ("lr", LogisticRegression(C=best_C, class_weight="balanced",
                                             max_iter=2000,
                                             random_state=RANDOM_SEED))])
    lr.fit(Xtr, ytr)
    results["validation"]["logistic_regression"] = evaluate(
        yva, lr.predict(Xva), lr.predict_proba(Xva))
    results["lr_grid"] = lr_grid
    results["lr_best_C"] = best_C
    results["lr_coefficients"] = {
        name: {f: float(v) for f, v in zip(FEATURES, coef)}
        for name, coef in zip(["Low", "Medium", "High"],
                              lr.named_steps["lr"].coef_)}

    # --- Random Forest: unscaled, small grid, validation macro-F1 only ---
    rf_grid = []
    best_rf, best_params, best_score = None, None, -1.0
    for max_depth, min_leaf, max_feat in itertools.product(
            [None, 10, 20], [5, 20], ["sqrt", None]):
        params = {"n_estimators": 200, "max_depth": max_depth,
                  "min_samples_leaf": min_leaf, "max_features": max_feat}
        rf = RandomForestClassifier(class_weight="balanced_subsample",
                                    random_state=RANDOM_SEED, n_jobs=-1, **params)
        rf.fit(Xtr, ytr)
        score = f1_score(yva, rf.predict(Xva), average="macro")
        rf_grid.append({**{k: str(v) for k, v in params.items()},
                        "validation_macro_f1": float(score)})
        print(f"RF {params}: val macro-F1={score:.4f}")
        if score > best_score:
            best_rf, best_params, best_score = rf, params, score
    results["validation"]["random_forest"] = evaluate(
        yva, best_rf.predict(Xva), best_rf.predict_proba(Xva))
    results["rf_grid"] = rf_grid
    results["rf_best_params"] = {k: (v if not isinstance(v, type(None)) else None)
                                 for k, v in best_params.items()}

    # --- Importances ---
    results["rf_impurity_importance"] = {
        f: float(v) for f, v in zip(FEATURES, best_rf.feature_importances_)}
    perm = permutation_importance(best_rf, Xva, yva, n_repeats=5,
                                  random_state=RANDOM_SEED, scoring="f1_macro",
                                  n_jobs=-1)
    results["rf_permutation_importance_validation"] = {
        f: {"mean": float(m), "std": float(s)}
        for f, m, s in zip(FEATURES, perm.importances_mean, perm.importances_std)}

    # --- Freeze: save models + metadata ---
    (ROOT / "models").mkdir(exist_ok=True)
    joblib.dump(lr, ROOT / "models/logistic_regression.joblib")
    joblib.dump(best_rf, ROOT / "models/random_forest.joblib")
    metadata = {
        "features": FEATURES,
        "class_labels": {"0": "Low", "1": "Medium", "2": "High"},
        "seed": RANDOM_SEED,
        "embargo_sessions_each_side": EMBARGO_SESSIONS,
        "split_cutoffs": {k: {"first_date": summary[k]["first_date"],
                              "last_date": summary[k]["last_date"],
                              "rows": summary[k]["rows"]}
                          for k in ("train", "validation", "test", "embargo")},
        "majority_class": majority,
        "volatility_rule": results["volatility_rule"],
        "lr_best_C": best_C,
        "rf_best_params": results["rf_best_params"],
        "validation_macro_f1": {k: v["macro_f1"]
                                for k, v in results["validation"].items()},
        "trained_on": "train split only; hyperparameters by validation macro-F1",
        "saved_date": date.today().isoformat(),
    }
    (ROOT / "models/metadata.json").write_text(json.dumps(metadata, indent=2))
    (ROOT / "reports/gate_c_validation.json").write_text(json.dumps(results, indent=2))
    print("Saved models + metadata + reports/gate_c_validation.json")
    print("Validation macro-F1:", metadata["validation_macro_f1"])


if __name__ == "__main__":
    main()
