"""Gate C — chronological splits with embargo.

Interpretation (documented per Danial's instruction):
- Take the sorted unique calendar dates present in the valid rows.
- Raw segments by date position: oldest 70% of dates = train,
  next 15% = validation, newest 15% = test. Same cutoffs all tickers.
- Embargo: remove the 5 sessions on EITHER side of each boundary,
  i.e. the last 5 train dates and first 5 validation dates around the
  train/validation boundary, and the last 5 validation dates and
  first 5 test dates around the validation/test boundary.
  Embargoed rows belong to no split.
"""
from __future__ import annotations

import pandas as pd

from config import SPLIT_FRACTIONS

EMBARGO_SESSIONS = 5


def split_dates(dates: pd.Series) -> dict:
    unique = sorted(pd.to_datetime(dates).dt.normalize().unique())
    n = len(unique)
    i1 = int(SPLIT_FRACTIONS[0] * n)                       # 70% boundary
    i2 = int((SPLIT_FRACTIONS[0] + SPLIT_FRACTIONS[1]) * n)  # 85% boundary
    e = EMBARGO_SESSIONS
    return {
        "n_unique_dates": n,
        "boundary1_index": i1,
        "boundary2_index": i2,
        "train_dates": unique[: i1 - e],
        "embargo1_dates": unique[i1 - e: i1 + e],
        "validation_dates": unique[i1 + e: i2 - e],
        "embargo2_dates": unique[i2 - e: i2 + e],
        "test_dates": unique[i2 + e:],
    }


def assign_splits(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return df with a 'split' column (train/validation/test/embargo)."""
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    parts = split_dates(df["date"])
    mapping = {}
    for name in ("train", "validation", "test"):
        for d in parts[f"{name}_dates"]:
            mapping[d] = name
    for d in parts["embargo1_dates"] + parts["embargo2_dates"]:
        mapping[d] = "embargo"
    df["split"] = df["date"].map(mapping)
    assert df["split"].notna().all()
    return df, parts


def split_summary(df: pd.DataFrame) -> dict:
    out = {}
    for name in ("train", "validation", "test", "embargo"):
        sub = df[df["split"] == name]
        counts = sub["label"].value_counts().reindex([0, 1, 2], fill_value=0)
        out[name] = {
            "rows": int(len(sub)),
            "first_date": sub["date"].min().strftime("%Y-%m-%d") if len(sub) else None,
            "last_date": sub["date"].max().strftime("%Y-%m-%d") if len(sub) else None,
            "class_counts": {int(k): int(v) for k, v in counts.items()},
            "class_pct": {int(k): round(100 * v / len(sub), 2) if len(sub) else 0.0
                          for k, v in counts.items()},
        }
    return out
