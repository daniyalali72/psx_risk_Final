"""Refresh price data with psxdata and rebuild the processed datasets.

    python src/refresh_data.py              # all 15 tickers, up to yesterday
    python src/refresh_data.py --include-today   # only after the market closes

What it does:
  1. Fetches full daily OHLCV history per ticker via the `psxdata` library
     (scrapes dps.psx.com.pk) into data/refreshed/<TICKER>.csv.
     data/raw/ is never touched.
  2. Drops today's row by default (the live bar is incomplete until close).
  3. Compares against the previous refresh and reports changed/dropped rows.
  4. Re-runs cleaning -> features -> labels and writes
     data/processed/{prices_clean,dataset_gate_b,dataset_valid}.csv
     (same files the API and training read).
  5. Writes reports/refresh_latest.json. Older stage reports are not overwritten.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import build  # noqa: E402
from data_pipeline import OHLCV, build_dataset  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REFRESHED_DIR = ROOT / "data" / "refreshed"
PROCESSED_DIR = ROOT / "data" / "processed"
TICKERS = ["OGDC", "PPL", "POL", "HBL", "MEBL", "UBL", "MCB", "LUCK",
           "MLCF", "DGKC", "FFC", "EFERT", "SYS", "TRG", "HUBC"]
DEFAULT_START = "2016-01-01"


def normalize(df: pd.DataFrame, today: date, include_today: bool = False) -> pd.DataFrame:
    """Keep date+OHLCV, drop incomplete 'today' bar, dedupe, sort ascending."""
    out = df[["date", *OHLCV]].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
    out = out.dropna(subset=["date"])
    cutoff = pd.Timestamp(today)
    out = out[out["date"] <= cutoff] if include_today else out[out["date"] < cutoff]
    out = out.drop_duplicates(subset=["date"], keep="first")
    return out.sort_values("date").reset_index(drop=True)


def diff_vs_previous(old: pd.DataFrame, new: pd.DataFrame) -> dict:
    """Rows present in both whose OHLCV changed, and old rows that vanished."""
    m = old.merge(new, on="date", how="left", suffixes=("_old", "_new"),
                  indicator=True)
    dropped = int((m["_merge"] == "left_only").sum())
    both = m[m["_merge"] == "both"]
    changed = pd.Series(False, index=both.index)
    for c in OHLCV:
        changed |= ~((both[f"{c}_old"] - both[f"{c}_new"]).abs() < 1e-9)
    return {"rows_changed": int(changed.sum()), "rows_dropped": dropped,
            "rows_added": int(len(new) - len(both))}


def fetch_ticker(symbol: str, start: str, end: str, retries: int = 2) -> pd.DataFrame:
    import psxdata  # imported lazily so tests don't need network/library
    last_err = None
    for attempt in range(retries + 1):
        try:
            df = psxdata.stocks(symbol, start=start, end=end)
            if df is None or len(df) == 0:
                raise ValueError("empty result")
            return df
        except Exception as e:  # network/site errors: retry, then give up
            last_err = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{symbol}: fetch failed ({last_err})")


def rebuild_processed(raw_dir: Path = REFRESHED_DIR,
                      out_dir: Path = PROCESSED_DIR) -> dict:
    """Clean -> features -> labels from raw_dir, write the processed CSVs."""
    clean, summary = build_dataset(raw_dir)
    data = build(clean)
    out_dir.mkdir(parents=True, exist_ok=True)
    clean.to_csv(out_dir / "prices_clean.csv", index=False)
    data.to_csv(out_dir / "dataset_gate_b.csv", index=False)
    valid = data[data["valid"]]
    valid.to_csv(out_dir / "dataset_valid.csv", index=False)
    summary["valid_rows"] = int(len(valid))
    summary["valid_date_max"] = valid["date"].max().strftime("%Y-%m-%d")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tickers", nargs="*", default=TICKERS)
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--include-today", action="store_true",
                    help="keep today's bar (only after the market has closed)")
    args = ap.parse_args()

    REFRESHED_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today()
    report: dict = {"run_at": datetime.now().isoformat(timespec="seconds"),
                    "include_today": args.include_today, "tickers": {}}
    failed = []
    for sym in args.tickers:
        path = REFRESHED_DIR / f"{sym}.csv"
        try:
            raw = fetch_ticker(sym, args.start, today.isoformat())
        except RuntimeError as e:
            print(f"[FAIL] {e}")
            failed.append(sym)
            report["tickers"][sym] = {"status": "failed", "error": str(e)}
            continue
        new = normalize(raw, today, args.include_today)
        info = {"status": "ok", "rows": int(len(new)),
                "first": new["date"].min().strftime("%Y-%m-%d"),
                "last": new["date"].max().strftime("%Y-%m-%d"),
                "anomaly_flags": int(raw["is_anomaly"].sum())
                if "is_anomaly" in raw else None}
        if path.exists():
            old = pd.read_csv(path, parse_dates=["date"])
            info["vs_previous"] = diff_vs_previous(old, new)
        new.to_csv(path, index=False)
        report["tickers"][sym] = info
        print(f"[ok] {sym}: {info['rows']} rows {info['first']}..{info['last']}")

    if failed and any(not (REFRESHED_DIR / f"{s}.csv").exists() for s in failed):
        print(f"Aborting rebuild: no data for {failed}")
        sys.exit(1)

    summary = rebuild_processed()
    report["failed_kept_previous_file"] = failed
    report["dataset"] = {k: summary[k] for k in
                         ("total_rows_clean", "valid_rows", "date_min",
                          "date_max", "valid_date_max", "total_jumps")}
    (ROOT / "reports" / "refresh_latest.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report["dataset"], indent=2))
    if failed:
        print(f"WARNING: {failed} failed; previous files were reused.")


if __name__ == "__main__":
    main()
