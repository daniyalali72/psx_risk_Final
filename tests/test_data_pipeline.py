import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from data_pipeline import clean_ticker  # noqa: E402


def raw(rows):
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])
    df["ticker"] = "TEST"
    return df


def test_sorts_ascending_from_newest_first():
    df = raw([
        ("2024-01-03", 10, 11, 9, 10.5, 100),
        ("2024-01-02", 9, 10, 8, 9.5, 90),
        ("2024-01-01", 8, 9, 7, 8.5, 80),
    ])
    clean, _ = clean_ticker(df)
    assert clean["date"].is_monotonic_increasing
    assert clean["close"].tolist() == [8.5, 9.5, 10.5]


def test_duplicates_and_invalid_removed():
    df = raw([
        ("2024-01-02", 9, 10, 8, 9.5, 90),
        ("2024-01-02", 9, 10, 8, 9.5, 90),   # duplicate date
        ("2024-01-01", -1, 9, 7, 8.5, 80),   # invalid price
        ("2024-01-03", 10, 9, 11, 10.5, 100),  # high < low
    ])
    clean, stats = clean_ticker(df)
    assert len(clean) == 1
    assert stats["duplicate_dates"] == 1
    assert stats["invalid_rows"] == 2


def test_corporate_action_jump_flagged_not_removed():
    df = raw([
        ("2024-01-01", 100, 101, 99, 100, 100),
        ("2024-01-02", 80, 81, 79, 80, 100),  # -20% jump
        ("2024-01-03", 81, 82, 80, 81, 100),
    ])
    clean, stats = clean_ticker(df)
    assert len(clean) == 3
    assert stats["corporate_action_like_jumps"] == 1
    assert stats["jump_dates"] == ["2024-01-02"]
