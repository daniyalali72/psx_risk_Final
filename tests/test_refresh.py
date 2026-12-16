"""Data-refresh tests (synthetic data; no network, no data/)."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import refresh_data as rd  # noqa: E402


def test_normalize_drops_today_sorts_ascending_dedupes():
    raw = pd.DataFrame({
        "date": ["2026-12-16", "2026-12-15", "2026-12-14", "2026-12-14"],
        "open": [1, 2, 3, 3], "high": [1, 2, 3, 3], "low": [1, 2, 3, 3],
        "close": [1, 2, 3, 3], "volume": [10, 20, 30, 30], "is_anomaly": False})
    out = rd.normalize(raw, date(2026, 12, 16))
    assert list(out["date"].dt.strftime("%Y-%m-%d")) == ["2026-12-14", "2026-12-15"]
    assert "is_anomaly" not in out
    assert len(rd.normalize(raw, date(2026, 12, 16), include_today=True)) == 3


def test_diff_vs_previous_detects_revisions():
    old = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-02"]),
                        "open": 1.0, "high": 1.0, "low": 1.0, "close": [1.0, 2.0], "volume": 5})
    new = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-02", "2026-12-03"]),
                        "open": 1.0, "high": 1.0, "low": 1.0, "close": [1.0, 2.5, 3.0], "volume": 5})
    d = rd.diff_vs_previous(old, new)
    assert d == {"rows_changed": 1, "rows_dropped": 0, "rows_added": 1}
