"""Feature tests — fully self-contained synthetic data.

Runs on a clean clone: no data/ dependency, no module-level skip.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from features import add_features, FEATURE_COLUMNS, NON_MARKET_FEATURES  # noqa: E402


def synthetic_clean(n=300, seed=11):
    """Synthetic clean prices for 4 tickers (no jumps: returns clipped)."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2021-01-04", periods=n)
    rows = []
    for ticker in ("AAA", "BBB", "CCC", "DDD"):
        rets = np.clip(rng.normal(0.0004, 0.012, n), -0.05, 0.05)
        close = 100.0 * np.cumprod(1.0 + rets)
        volume = rng.integers(500, 5000, n)
        for d, c, v in zip(dates, close, volume):
            rows.append({"date": d, "ticker": ticker, "open": c,
                         "high": c * 1.01, "low": c * 0.99, "close": c,
                         "volume": int(v)})
    return pd.DataFrame(rows), dates


CLEAN, DATES = synthetic_clean()


def test_truncation_leakage():
    full = add_features(CLEAN)
    cut_date = DATES[200]
    truncated = add_features(CLEAN[CLEAN["date"] <= cut_date])
    for ticker in ["AAA", "BBB", "CCC"]:
        f = full[(full.ticker == ticker) & (full.date == cut_date)]
        t = truncated[(truncated.ticker == ticker) & (truncated.date == cut_date)]
        assert len(f) == len(t) == 1
        for col in FEATURE_COLUMNS:  # includes market proxy features
            assert np.isclose(f[col].iloc[0], t[col].iloc[0], rtol=0, atol=1e-12), \
                (ticker, col, f[col].iloc[0], t[col].iloc[0])


def test_per_ticker_isolation():
    base = add_features(CLEAN)
    modified = CLEAN.copy()
    mask = modified.ticker == "AAA"
    modified.loc[mask, ["open", "high", "low", "close"]] *= 1.5
    changed = add_features(modified)
    for ticker in ["BBB", "CCC"]:
        b = base[base.ticker == ticker].reset_index(drop=True)
        c = changed[changed.ticker == ticker].reset_index(drop=True)
        pd.testing.assert_frame_equal(
            b[NON_MARKET_FEATURES], c[NON_MARKET_FEATURES], check_exact=False,
            rtol=0, atol=1e-12)


def test_jump_in_lookback_invalidates_feature():
    n = 80
    closes = [100.0] * 40 + [80.0] * 40  # -20% jump at index 40
    df = pd.DataFrame({
        "date": pd.bdate_range("2024-01-01", periods=n), "ticker": "TEST",
        "open": closes, "high": closes, "low": closes, "close": closes,
        "volume": [1000] * n,
    })
    out = add_features(df)
    # warm-up: first 59 rows invalid regardless
    assert not out["feature_valid"].iloc[:59].any()
    # jump at 40 within [t-59, t] for t=59..79 -> all invalid here
    assert not out["feature_valid"].iloc[59:].any()
    assert out["jump_in_lookback"].iloc[40]
    # clean series of same length: valid from index 59
    df2 = df.copy(); df2[["open", "high", "low", "close"]] = 100.0
    out2 = add_features(df2)
    assert out2["feature_valid"].iloc[59:].all()
    assert not out2["jump_in_lookback"].any()


def test_warmup_and_ratios_only():
    out = add_features(CLEAN)
    ogdc = out[out.ticker == "AAA"].reset_index(drop=True)
    assert ogdc["feature_valid"].iloc[59] or ogdc["jump_in_lookback"].iloc[59]
    # features are ratios/returns: drawdown in [-1, 0], rsi in [0, 100]
    assert out["drawdown_60"].dropna().between(-1, 0).all()
    assert out["rsi_14"].dropna().between(0, 100).all()


def test_market_proxy_excludes_jump_ticker():
    """Fake -80% jump in one ticker must not contaminate market features.

    Construction: 3 synthetic tickers (X, Y, Z), 90 business days, small
    deterministic daily returns (no jumps). Version A: X's prices from
    session 60 onward are scaled by 0.2, so X's ret_1d at session 60 is
    approx -80% (jump-flagged) while all its other daily returns are
    unchanged. Version B (baseline "without that ticker's jump"): X has
    no row at session 60, and X's prices from session 61 onward are
    rescaled so X's ret_1d at session 61 and every later session are
    identical to version A. Hence in B, X simply does not contribute to
    the market average at session 60, and contributes identically on all
    other dates. With the fix, mkt_ret_1d and mkt_vol_20 at session 60
    and the following 20 sessions must be identical in A and B.
    """
    n, inj = 90, 60
    dates = pd.bdate_range("2024-01-01", periods=n)
    rng = np.random.default_rng(7)
    base = {}
    for ticker in ("X", "Y", "Z"):
        rets = rng.normal(0.0005, 0.008, n)
        rets[0] = 0.0
        base[ticker] = 100.0 * np.cumprod(1.0 + rets)

    def frame(closes_by_ticker, drop_x_at=None):
        rows = []
        for ticker, closes in closes_by_ticker.items():
            for i, (d, c) in enumerate(zip(dates, closes)):
                if ticker == "X" and i == drop_x_at:
                    continue
                rows.append({"date": d, "ticker": ticker, "open": c,
                             "high": c, "low": c, "close": c,
                             "volume": 1000})
        return pd.DataFrame(rows)

    # Version A: -80% jump in X at session `inj`, scaled thereafter.
    closes_a = {t: c.copy() for t, c in base.items()}
    closes_a["X"][inj:] *= 0.2
    # Version B: X missing at `inj`; rescale X from inj+1 so its returns
    # at inj+1 onward match version A exactly.
    closes_b = {t: c.copy() for t, c in base.items()}
    ret_inj1 = closes_a["X"][inj + 1] / closes_a["X"][inj] - 1.0
    closes_b["X"][inj + 1] = closes_b["X"][inj - 1] * (1.0 + ret_inj1)
    scale = closes_b["X"][inj + 1] / closes_a["X"][inj + 1]
    closes_b["X"][inj + 2:] = closes_a["X"][inj + 2:] * scale

    out_a = add_features(frame(closes_a))
    out_b = add_features(frame(closes_b, drop_x_at=inj))

    # Sanity: X really is jump-flagged at inj in A, and a naive mean
    # including the -80% return WOULD differ from the cleaned proxy.
    x_a = out_a[out_a.ticker == "X"].reset_index(drop=True)
    assert x_a["ret_1d"].iloc[inj] < -0.79
    day = out_a[out_a.date == dates[inj]]
    naive = day["ret_1d"].mean()
    assert abs(naive - day["mkt_ret_1d"].iloc[0]) > 0.1

    # Market features identical at inj and the following 20 sessions.
    for i in range(inj, inj + 21):
        a = out_a[out_a.date == dates[i]].iloc[0]
        b = out_b[out_b.date == dates[i]].iloc[0]
        assert np.isclose(a["mkt_ret_1d"], b["mkt_ret_1d"], rtol=0, atol=1e-12), i
        assert np.isclose(a["mkt_vol_20"], b["mkt_vol_20"], rtol=0, atol=1e-12), i

    # Other tickers' rows on the jump date stay valid.
    others = out_a[(out_a.date == dates[inj]) & (out_a.ticker != "X")]
    assert others["feature_valid"].all()
