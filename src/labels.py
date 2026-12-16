"""Risk labels — the ONLY place future data is used. Separate from features.

Per ticker, ascending date:
  drop_t = max(0, (Close_t - min(Low_{t+1..t+5})) / Close_t)
  Low (0): drop < 2% | Medium (1): 2% <= drop < 5% | High (2): drop >= 5%
Boundary care: comparisons use drop + EPS >= threshold with EPS=1e-12, so a
drop that is exactly 2%/5% in decimal (e.g. Close=100, min Low=98/95) is
Medium/High even if binary floating point represents it a hair below.
Last 5 rows per ticker: label = -1 (no label), drop = NaN.
label_valid=False if no label OR a flagged jump date falls in t+1..t+5.
"""
import numpy as np
import pandas as pd

from config import HORIZON_SESSIONS, LOW_RISK_THRESHOLD_PCT, HIGH_RISK_THRESHOLD_PCT
from jumps import jump_mask

EPS = 1e-12
LOW_T = LOW_RISK_THRESHOLD_PCT / 100.0
HIGH_T = HIGH_RISK_THRESHOLD_PCT / 100.0
NO_LABEL = -1


def classify_drop(drop: float) -> int:
    if pd.isna(drop):
        return NO_LABEL
    if drop + EPS >= HIGH_T:
        return 2
    if drop + EPS >= LOW_T:
        return 1
    return 0


def add_labels(df: pd.DataFrame) -> pd.DataFrame:
    """df: clean prices (date, ticker, OHLCV), any row order. Returns all rows
    sorted by ticker/date with drop, label, label_valid added."""
    out = []
    for _, g in df.sort_values(["ticker", "date"]).groupby("ticker", sort=True):
        g = g.copy().reset_index(drop=True)
        # min Low over the next 5 sessions (t+1..t+5); NaN for last 5 rows
        future_min_low = pd.Series(
            [g["low"].iloc[i + 1: i + 1 + HORIZON_SESSIONS].min()
             if i + HORIZON_SESSIONS < len(g) else np.nan
             for i in range(len(g))], index=g.index)
        g["drop"] = ((g["close"] - future_min_low) / g["close"]).clip(lower=0)
        g["label"] = [classify_drop(d) for d in g["drop"]]
        jumps = jump_mask(g)
        jump_in_window = pd.Series(
            [bool(jumps.iloc[i + 1: i + 1 + HORIZON_SESSIONS].any())
             if i + HORIZON_SESSIONS < len(g) else False
             for i in range(len(g))], index=g.index)
        g["jump_in_label_window"] = jump_in_window
        g["label_valid"] = (g["label"] != NO_LABEL) & (~jump_in_window)
        out.append(g)
    return pd.concat(out, ignore_index=True)
