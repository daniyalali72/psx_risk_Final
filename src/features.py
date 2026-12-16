"""Features — ratios/returns only, backward-looking per ticker, no center=True.
Features at date t use only data up to and including t.

Feature list (lookback = sessions of closes/volumes touched, incl. t):
  ret_1d/5d/10d/20d      close_t/close_{t-N} - 1                (N+1)
  vol_5/10/20            std (ddof=1) of trailing N daily returns (N+1)
  drawdown_20/60         close_t / max(close_{t-N+1..t}) - 1    (N)
  close_sma5/20/50       close_t / SMA_N(close) - 1             (N)
  rsi_14                 Wilder RSI(14); valid from session 15 (index 14),
                         seeded with SMA of first 14 gains/losses, then
                         Wilder smoothing (recursive; jump-flag window
                         capped at MAX_LOOKBACK, influence decays)
  volume_ratio_20        volume_t / mean(volume_{t-19..t})      (20)
  volume_change_5        volume_t / volume_{t-5} - 1            (6)
  mkt_ret_1d             market proxy: equal-weight mean ret_1d across
                         tickers present on that date, EXCLUDING any
                         ticker whose ret_1d that date is a flagged
                         corporate-action jump (|ret| > 10.1%), so splits/
                         bonus issues do not contaminate the proxy  (2)
  mkt_vol_20             market proxy: trailing 20-date std (ddof=1)
                         of the cleaned mkt_ret_1d               (21 dates)

MAX_LOOKBACK = 60 sessions (drawdown_60). Warm-up: first 59 rows per ticker
(index 0..58) cannot have all features. feature_valid=False if any feature
is NaN OR a flagged jump date d lies in [t-59, t] (the maximum lookback
window). Rows are kept; the flag marks usability.
"""
import numpy as np
import pandas as pd

from config import CORPORATE_ACTION_THRESHOLD
from jumps import jump_mask

MAX_LOOKBACK = 60
FEATURE_COLUMNS = [
    "ret_1d", "ret_5d", "ret_10d", "ret_20d",
    "vol_5", "vol_10", "vol_20",
    "drawdown_20", "drawdown_60",
    "close_sma5", "close_sma20", "close_sma50",
    "rsi_14", "volume_ratio_20", "volume_change_5",
    "mkt_ret_1d", "mkt_vol_20",
]
NON_MARKET_FEATURES = [c for c in FEATURE_COLUMNS if not c.startswith("mkt_")]


def wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    rsi = pd.Series(np.nan, index=close.index, dtype=float)
    if len(close) <= period:
        return rsi
    avg_gain = gain.iloc[1:period + 1].mean()
    avg_loss = loss.iloc[1:period + 1].mean()
    def to_rsi(ag, al):
        if al == 0:
            return 100.0 if ag > 0 else 50.0
        return 100.0 - 100.0 / (1.0 + ag / al)
    rsi.iloc[period] = to_rsi(avg_gain, avg_loss)
    for i in range(period + 1, len(close)):
        avg_gain = (avg_gain * (period - 1) + gain.iloc[i]) / period
        avg_loss = (avg_loss * (period - 1) + loss.iloc[i]) / period
        rsi.iloc[i] = to_rsi(avg_gain, avg_loss)
    return rsi


def _ticker_features(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy().reset_index(drop=True)
    c, v = g["close"], g["volume"]
    daily = c.pct_change()
    for n in (1, 5, 10, 20):
        g[f"ret_{n}d"] = c / c.shift(n) - 1
    for n in (5, 10, 20):
        g[f"vol_{n}"] = daily.rolling(n).std(ddof=1)
    for n in (20, 60):
        g[f"drawdown_{n}"] = c / c.rolling(n).max() - 1
    for n in (5, 20, 50):
        g[f"close_sma{n}"] = c / c.rolling(n).mean() - 1
    g["rsi_14"] = wilder_rsi(c, 14)
    g["volume_ratio_20"] = v / v.rolling(20).mean()
    g["volume_change_5"] = v / v.shift(5) - 1
    jumps = jump_mask(g)
    # jump within [t-59, t]: trailing MAX_LOOKBACK window incl. t
    g["jump_in_lookback"] = (
        jumps.rolling(MAX_LOOKBACK, min_periods=1).max().astype(bool))
    return g


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """df: clean prices. Returns all rows sorted ticker/date with features,
    jump_in_lookback and feature_valid."""
    parts = [_ticker_features(g) for _, g in
             df.sort_values(["ticker", "date"]).groupby("ticker", sort=True)]
    data = pd.concat(parts, ignore_index=True)
    # Market proxy (equal-weight across tickers present each date; past only).
    # A ticker's ret_1d is set to NaN on dates where it is a flagged
    # corporate-action jump (|ret_1d| > 10.1%, same rule as jump_mask), so
    # splits/bonus issues do not contaminate the proxy; the remaining
    # tickers that date are averaged. Other tickers' rows stay valid:
    # feature_valid below depends only on feature NaNs and the ticker's
    # OWN jump_in_lookback.
    cleaned_ret = data["ret_1d"].where(
        data["ret_1d"].abs() <= CORPORATE_ACTION_THRESHOLD)
    mkt = cleaned_ret.groupby(data["date"]).mean().rename("mkt_ret_1d")
    mkt_vol = mkt.rolling(20).std(ddof=1).rename("mkt_vol_20")
    data = data.merge(mkt, on="date", how="left").merge(mkt_vol, on="date", how="left")
    data = data.sort_values(["ticker", "date"]).reset_index(drop=True)
    data["feature_valid"] = (
        data[FEATURE_COLUMNS].notna().all(axis=1) & ~data["jump_in_lookback"])
    return data
