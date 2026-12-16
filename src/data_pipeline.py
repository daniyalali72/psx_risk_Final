"""Stage 1 — data loading and cleaning.

Raw CSVs in data/raw/ are read-only and sorted newest-first.
Everything here sorts ascending by date per ticker before computing.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from config import CORPORATE_ACTION_THRESHOLD

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OHLCV = ["open", "high", "low", "close", "volume"]


def ticker_from_filename(path: Path) -> str:
    return path.name.replace("_historical.csv", "").replace(".csv", "").upper()


def load_raw_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    df["ticker"] = ticker_from_filename(path)
    return df


def clean_ticker(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean one ticker's raw frame; return (clean_df, quality_stats)."""
    stats: dict = {"ticker": df["ticker"].iloc[0], "rows_raw": int(len(df))}
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    stats["bad_dates"] = int(df["date"].isna().sum())
    df = df.dropna(subset=["date"])

    for col in OHLCV:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    stats["missing_values"] = {c: int(df[c].isna().sum()) for c in OHLCV}
    df = df.dropna(subset=OHLCV)

    dup_mask = df.duplicated(subset=["date"], keep="first")
    stats["duplicate_dates"] = int(dup_mask.sum())
    df = df[~dup_mask]

    invalid = (
        (df["open"] <= 0) | (df["high"] <= 0) | (df["low"] <= 0)
        | (df["close"] <= 0) | (df["high"] < df["low"]) | (df["volume"] < 0)
    )
    stats["invalid_rows"] = int(invalid.sum())
    df = df[~invalid]

    # Raw files are newest-first: ALWAYS sort ascending before computation.
    df = df.sort_values("date").reset_index(drop=True)

    df["daily_return"] = df["close"].pct_change()
    jumps = df["daily_return"].abs() > CORPORATE_ACTION_THRESHOLD
    stats["corporate_action_like_jumps"] = int(jumps.sum())
    stats["jump_dates"] = [d.strftime("%Y-%m-%d") for d in df.loc[jumps, "date"]]
    stats["zero_volume_days"] = int((df["volume"] == 0).sum())
    gaps = df["date"].diff().dt.days
    stats["max_calendar_gap_days"] = int(gaps.max()) if len(df) > 1 else 0
    stats["rows_clean"] = int(len(df))
    stats["date_min"] = df["date"].min().strftime("%Y-%m-%d")
    stats["date_max"] = df["date"].max().strftime("%Y-%m-%d")
    return df[["date", "ticker", *OHLCV]], stats


def build_dataset(raw_dir: Path = RAW_DIR) -> tuple[pd.DataFrame, dict]:
    frames, report = [], {}
    for path in sorted(raw_dir.glob("*.csv")):
        clean, stats = clean_ticker(load_raw_file(path))
        frames.append(clean)
        report[stats["ticker"]] = stats
    data = pd.concat(frames, ignore_index=True).sort_values(
        ["ticker", "date"]).reset_index(drop=True)
    summary = {
        "tickers": sorted(report),
        "total_rows_clean": int(len(data)),
        "total_rows_raw": int(sum(s["rows_raw"] for s in report.values())),
        "total_duplicates": int(sum(s["duplicate_dates"] for s in report.values())),
        "total_invalid": int(sum(s["invalid_rows"] for s in report.values())),
        "total_jumps": int(sum(s["corporate_action_like_jumps"] for s in report.values())),
        "date_min": data["date"].min().strftime("%Y-%m-%d"),
        "date_max": data["date"].max().strftime("%Y-%m-%d"),
        "per_ticker": report,
    }
    return data, summary


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    data, summary = build_dataset()
    data.to_csv(PROCESSED_DIR / "prices_clean.csv", index=False)
    (ROOT / "reports" / "stage1_quality.json").write_text(json.dumps(summary, indent=2))
    print(f"tickers={len(summary['tickers'])} rows_raw={summary['total_rows_raw']} "
          f"rows_clean={summary['total_rows_clean']} duplicates={summary['total_duplicates']} "
          f"invalid={summary['total_invalid']} jumps={summary['total_jumps']} "
          f"range={summary['date_min']}..{summary['date_max']}")


if __name__ == "__main__":
    main()
