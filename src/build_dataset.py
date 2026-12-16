"""Gate B: build labelled feature dataset + reports/gate_b.md.
No splits, no models. Keeps every row; validity via flags.
Outputs:
  data/processed/dataset_gate_b.csv  all rows with features/labels/flags
  data/processed/dataset_valid.csv   valid rows only (label_valid & feature_valid)
"""
from pathlib import Path
import pandas as pd

from features import add_features, FEATURE_COLUMNS, MAX_LOOKBACK
from labels import add_labels
from jumps import jump_mask

ROOT = Path(__file__).resolve().parent.parent
NAMES = {0: "Low", 1: "Medium", 2: "High"}


def load_clean() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data/processed/prices_clean.csv", parse_dates=["date"])
    return df.sort_values(["ticker", "date"]).reset_index(drop=True)


def build(df: pd.DataFrame) -> pd.DataFrame:
    feats = add_features(df)
    labs = add_labels(df)[["date", "ticker", "drop", "label",
                           "jump_in_label_window", "label_valid"]]
    data = feats.merge(labs, on=["date", "ticker"], how="left")
    data["valid"] = data["label_valid"] & data["feature_valid"]
    return data.sort_values(["ticker", "date"]).reset_index(drop=True)


def per_ticker_table(df: pd.DataFrame) -> pd.DataFrame:
    union = pd.Index(sorted(df["date"].unique()))
    pos = {d: i for i, d in enumerate(union)}
    rows = []
    for ticker, g in df.groupby("ticker"):
        idx = [pos[d] for d in g["date"]]
        gaps = [b - a - 1 for a, b in zip(idx, idx[1:])]
        cal = g["date"].diff().dt.days
        rows.append({
            "Ticker": ticker,
            "First date": g["date"].min().strftime("%Y-%m-%d"),
            "Last date": g["date"].max().strftime("%Y-%m-%d"),
            "Rows": len(g),
            "Longest gap (sessions)": max(gaps) if gaps else 0,
            "Longest gap (calendar days)": int(cal.max()),
        })
    return pd.DataFrame(rows)


def jumps_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for ticker, g in df.groupby("ticker"):
        g = g.reset_index(drop=True)
        mask = jump_mask(g)
        for i in g.index[mask]:
            rows.append({
                "Ticker": ticker,
                "Date": g.loc[i, "date"].strftime("%Y-%m-%d"),
                "Previous close": g.loc[i - 1, "close"],
                "Close": g.loc[i, "close"],
                "Ratio close/prev": round(g.loc[i, "close"] / g.loc[i - 1, "close"], 4),
            })
    return pd.DataFrame(rows).sort_values(["Date", "Ticker"]).reset_index(drop=True)


def class_table(data: pd.DataFrame, group: str | None) -> pd.DataFrame:
    d = data.copy()
    if group == "year":
        d["year"] = d["date"].dt.year
    keys = [group] if group else []
    rows = []
    groups = d.groupby(keys[0]) if keys else [(None, d)]
    for key, g in groups:
        total = len(g)
        row = {}
        if group:
            row[group.capitalize()] = key
        row["Rows"] = total
        for lab in (0, 1, 2):
            n = int((g["label"] == lab).sum())
            row[f"{NAMES[lab]} n"] = n
            row[f"{NAMES[lab]} %"] = round(100 * n / total, 2) if total else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


def md(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False)


def main() -> None:
    clean = load_clean()
    data = build(clean)
    out = ROOT / "data/processed"
    data.to_csv(out / "dataset_gate_b.csv", index=False)
    data[data["valid"]].to_csv(out / "dataset_valid.csv", index=False)

    labelled = data[data["label"] != -1]
    valid = data[data["valid"]]
    high_before = 100 * (labelled["label"] == 2).mean()
    high_after = 100 * (valid["label"] == 2).mean()

    reasons = {
        "No label (last 5 rows per ticker)": int((data["label"] == -1).sum()),
        "Jump inside label window": int(data["jump_in_label_window"].sum()),
        "Warm-up (feature NaN)": int(data[FEATURE_COLUMNS].isna().any(axis=1).sum()),
        "Jump inside feature lookback (60 sessions)": int(data["jump_in_lookback"].sum()),
        "Excluded total (not valid)": int((~data["valid"]).sum()),
        "Valid rows": int(data["valid"].sum()),
        "Total rows": int(len(data)),
    }

    pt, jt = per_ticker_table(clean), jumps_table(clean)
    stop = ""
    if high_after < 5 or high_before < 5:
        stop = ("\n> **STOP FLAG: High-risk is under ~5% of rows "
                f"(before exclusions {high_before:.2f}% of labelled rows; "
                f"after exclusions {high_after:.2f}% of valid rows). "
                "Thresholds NOT adjusted — Danial to decide.**\n")

    report = f"""# Gate B Report — Stage 2 + Stage 3: Features & Labels

Date: 2026-12-10. Status: awaiting Danial's approval. No splits, no models,
no commit/push. Thresholds unchanged (Low <2%, Medium 2–<5%, High ≥5%,
5-session horizon).
{stop}
## (a) Per-ticker coverage
Longest gap in sessions = largest run of union-calendar trading dates
(all 15 tickers) missing between consecutive rows of the ticker.

{md(pt)}

## (b) Flagged jumps (|daily return| > 10.1%) — {len(jt)} total

{md(jt)}

## KSE-100 finding
No verified KSE-100 / index file exists anywhere in the project tree
(`data/raw/` contains only the 15 ticker CSVs). Market features are therefore
the equal-weight **market proxy** across the 15 tickers, named as such in
code and data (`mkt_ret_1d`, `mkt_vol_20`). Nothing is called KSE-100.

## Labels
drop = max(0, (Close_t − min(Low_t+1..t+5)) / Close_t); Low <2%,
Medium 2%–<5%, High ≥5%, with epsilon 1e-12 added before threshold
comparison so exact 2%/5% drops classify as Medium/High. Last 5 rows per
ticker have label −1 (no label). Every row is kept; `label_valid` is False
for no-label rows and rows with a flagged jump inside t+1..t+5.

## Features (ratios/returns only, backward-looking, per ticker)
| Feature | Definition | Lookback (sessions) |
|---|---|---|
| ret_1d/5d/10d/20d | close_t/close_t−N − 1 | N+1 |
| vol_5/10/20 | std (ddof=1) of trailing N daily returns | N+1 |
| drawdown_20/60 | close_t / max(close_t−N+1..t) − 1 | N |
| close_sma5/20/50 | close_t / SMA_N(close) − 1 | N |
| rsi_14 | Wilder RSI(14), valid from session 15 | recursive (flag window capped at 60) |
| volume_ratio_20 | volume_t / mean(volume_t−19..t) | 20 |
| volume_change_5 | volume_t / volume_t−5 − 1 | 6 |
| mkt_ret_1d | market proxy: equal-weight mean ret_1d that date, excluding any ticker jump-flagged that date | 2 |
| mkt_vol_20 | market proxy: trailing 20-date std of cleaned mkt_ret_1d | 21 dates |

Gate B fix (2026-12-10, pre-approval): market-proxy contamination removed —
a ticker's ret_1d is set to missing on dates where it is jump-flagged
(|ret_1d| > 10.1%) before averaging, and mkt_vol_20 is computed from the
cleaned series. Other tickers' rows on jump dates remain valid:
`feature_valid` depends only on feature NaNs and the ticker's own
jump-in-lookback, never on another ticker's jump.

Maximum lookback = {MAX_LOOKBACK} sessions (drawdown_60); warm-up is the
first 59 rows per ticker. `feature_valid` is False if any feature is NaN or
a flagged jump lies in [t−59, t]. `valid = label_valid & feature_valid`.
Files: `data/processed/dataset_gate_b.csv` (all {len(data):,} rows with
flags) and `data/processed/dataset_valid.csv` ({len(valid):,} valid rows).

## Exclusions (rows kept, flagged; reasons overlap)
| Reason | Rows |
|---|---|
""" + "\n".join(f"| {k} | {v:,} |" for k, v in reasons.items()) + f"""

## Class distribution — BEFORE exclusions (all {len(labelled):,} labelled rows)
### Overall
{md(class_table(labelled, None))}
### Per ticker
{md(class_table(labelled, 'ticker'))}
### Per year
{md(class_table(labelled, 'year'))}

## Class distribution — AFTER exclusions ({len(valid):,} valid rows)
### Overall
{md(class_table(valid, None))}
### Per ticker
{md(class_table(valid, 'ticker'))}
### Per year
{md(class_table(valid, 'year'))}

High-risk share: {high_before:.2f}% of labelled rows before exclusions;
{high_after:.2f}% of valid rows after exclusions.

## Limitations
Small ex-dividend price drops below the 10.1% jump threshold are not
flagged, so they remain in the data and can contribute to features and
downside labels as if they were ordinary market moves.
MEBL, SYS and LUCK have missing-session gaps (longest gaps of 2, 2 and 5
sessions respectively versus the union trading calendar), so some of
their feature and label windows span slightly longer calendar periods
and skip sessions that other tickers traded.
"""
    (ROOT / "reports/gate_b.md").write_text(report)
    print(f"rows={len(data)} labelled={len(labelled)} valid={len(valid)} "
          f"jumps={len(jt)} high_before={high_before:.2f}% high_after={high_after:.2f}%")
    print(reasons)


if __name__ == "__main__":
    main()
