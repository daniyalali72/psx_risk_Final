import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from labels import add_labels, classify_drop  # noqa: E402


def frame(closes, lows, ticker="TEST"):
    n = len(closes)
    return pd.DataFrame({
        "date": pd.bdate_range("2024-01-01", periods=n),
        "ticker": ticker, "open": closes, "high": closes,
        "low": lows, "close": closes, "volume": [1000] * n,
    })


def test_boundary_classification():
    assert classify_drop(0.0) == 0
    assert classify_drop(0.0199) == 0
    assert classify_drop(0.02) == 1   # exactly 2% -> Medium
    assert classify_drop(0.0499) == 1
    assert classify_drop(0.05) == 2   # exactly 5% -> High
    assert classify_drop(0.20) == 2


def test_hand_built_labels():
    # Row0: close 100, min future low 98 -> drop exactly 2% -> Medium
    # Row1: close 100, min future low 95 -> drop exactly 5% -> High
    # Row2: close 100, min future low 98.01 -> Low
    # Row3: close 100, min future low 95.01 -> Medium
    # Row4: close 100, future lows all >=100 -> drop 0 -> Low
    closes = [100.0] * 10
    lows = [100.0, 100.0, 98.0, 95.0, 98.01, 95.01, 100.0, 100.0, 100.0, 100.0]
    # craft windows explicitly instead: use separate 6-row frames per case
    cases = [(98.0, 1), (95.0, 2), (98.01, 0), (95.01, 1), (100.0, 0), (90.0, 2)]
    for future_low, expected in cases:
        df = frame([100.0] * 6, [100.0, future_low, 100, 100, 100, 100])
        out = add_labels(df)
        assert out.loc[0, "label"] == expected, (future_low, out.loc[0, "drop"])
        assert out.loc[0, "label_valid"]


def test_last_five_rows_no_label():
    df = frame([100.0] * 10, [99.0] * 10)
    out = add_labels(df)
    assert (out["label"].iloc[-5:] == -1).all()
    assert (~out["label_valid"].iloc[-5:]).all()
    assert (out["label"].iloc[:5] != -1).all()


def test_jump_in_label_window_invalidates():
    # Jump on day 3: close 100 -> 80 (-20%). Rows 0..2 have day3 in t+1..t+5
    # window for t in [max(0,3-5)..2]; row with t=3 onward: window excludes day3.
    closes = [100.0, 100.0, 100.0, 80.0, 80.0, 80.0, 80.0, 80.0, 80.0, 80.0, 80.0]
    df = frame(closes, [c * 0.99 for c in closes])
    out = add_labels(df)
    assert not out.loc[0, "label_valid"]
    assert not out.loc[1, "label_valid"]
    assert not out.loc[2, "label_valid"]
    assert out.loc[3, "label_valid"]  # jump date is t itself, not in t+1..t+5
