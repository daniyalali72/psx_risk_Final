"""Shared evaluation metrics for Gate C (validation and test)."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (average_precision_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)

CLASSES = [0, 1, 2]
NAMES = {0: "Low", 1: "Medium", 2: "High"}


def evaluate(y_true, y_pred, y_proba=None) -> dict:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    out = {
        "n": int(len(y_true)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "high_precision": float(precision_score(y_true, y_pred, labels=[2],
                                                average="macro", zero_division=0)),
        "high_recall": float(recall_score(y_true, y_pred, labels=[2],
                                          average="macro", zero_division=0)),
        "high_f1": float(f1_score(y_true, y_pred, labels=[2],
                                  average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=CLASSES).tolist(),
        "class_prevalence": {NAMES[c]: float((y_true == c).mean()) for c in CLASSES},
    }
    if y_proba is not None:
        y_proba = np.asarray(y_proba)
        out["pr_auc_ovr"] = {
            NAMES[c]: float(average_precision_score((y_true == c).astype(int),
                                                   y_proba[:, i]))
            for i, c in enumerate(CLASSES)
        }
    else:
        out["pr_auc_ovr"] = None  # no scores available; reported as n/a
    return out
