import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bootstrap_ci import date_block_bootstrap  # noqa: E402


def test_bootstrap_identical_models_difference_zero():
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2024-01-01", periods=40)
    rows = []
    for d in dates:
        for _ in range(5):
            label = int(rng.integers(0, 3))
            rows.append({"date": d, "label": label,
                         "pred_a": label, "pred_b": label})
    df = pd.DataFrame(rows)
    out = date_block_bootstrap(df, ["pred_a", "pred_b"],
                               n_replicates=100, seed=42)
    diff = out["differences"]["pred_a_minus_pred_b"]
    assert diff["point"] == 0.0
    assert diff["ci95_low"] == 0.0 and diff["ci95_high"] == 0.0
    assert diff["includes_zero"]
    # Perfect predictions: point estimate inside its interval.
    m = out["models"]["pred_a"]
    assert m["ci95_low"] <= m["point_macro_f1"] <= m["ci95_high"]
