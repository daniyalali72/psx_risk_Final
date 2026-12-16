"""Self-contained split tests (synthetic data; no data/ dependency)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from splits import EMBARGO_SESSIONS, assign_splits  # noqa: E402


def synthetic():
    dates = pd.bdate_range("2020-01-01", periods=1000)
    rows = [{"date": d, "ticker": t, "label": i % 3}
            for t in ("AAA", "BBB") for i, d in enumerate(dates)]
    return assign_splits(pd.DataFrame(rows))


def test_split_dates_ordered_no_overlap():
    df, parts = synthetic()
    ranges = {k: (df[df.split == k].date.min(), df[df.split == k].date.max())
              for k in ("train", "validation", "test")}
    assert ranges["train"][1] < ranges["validation"][0]
    assert ranges["validation"][1] < ranges["test"][0]
    sets = [set(parts[f"{k}_dates"]) for k in ("train", "validation", "test")]
    assert not (sets[0] & sets[1]) and not (sets[1] & sets[2]) and not (sets[0] & sets[2])
    # 70/15/15 of 1000 dates, minus embargoes
    assert len(parts["train_dates"]) == 700 - EMBARGO_SESSIONS
    assert len(parts["validation_dates"]) == 150 - 2 * EMBARGO_SESSIONS
    assert len(parts["test_dates"]) == 150 - EMBARGO_SESSIONS


def test_embargo_at_least_five_sessions_each_side():
    df, parts = synthetic()
    unique = sorted(pd.to_datetime(df["date"]).dt.normalize().unique())
    pos = {d: i for i, d in enumerate(unique)}
    gap1 = pos[parts["validation_dates"][0]] - pos[parts["train_dates"][-1]] - 1
    gap2 = pos[parts["test_dates"][0]] - pos[parts["validation_dates"][-1]] - 1
    assert gap1 >= 2 * EMBARGO_SESSIONS
    assert gap2 >= 2 * EMBARGO_SESSIONS
    assert len(parts["embargo1_dates"]) == 2 * EMBARGO_SESSIONS
    assert len(parts["embargo2_dates"]) == 2 * EMBARGO_SESSIONS
    assert set(df[df.split == "embargo"].date.unique()) == set(
        parts["embargo1_dates"] + parts["embargo2_dates"])
