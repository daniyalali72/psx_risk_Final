# Stage 1 Report — Data Pipeline

Date: 2026-12-10. Status: awaiting Danial's approval.

## Done
- `src/data_pipeline.py`: loads raw CSVs (read-only), parses dates/numbers,
  removes duplicate dates and invalid rows (non-positive prices, high < low,
  negative volume), sorts ascending by date per ticker, flags
  corporate-action-like jumps (|daily return| > 10.1%) without adjusting.
- Output: `data/processed/prices_clean.csv` (git-ignored) and
  `reports/stage1_quality.json`.
- Tests: `tests/test_data_pipeline.py` — 3 passed (ascending sort from
  newest-first input, duplicate/invalid removal, jump flagging).

## Data quality results (executed)
- 15 tickers, 37,119 raw rows → 37,119 clean rows.
- 0 duplicate dates, 0 invalid rows, 0 missing OHLCV values.
- Date range: 2016-12-13 to 2026-12-09.
- 14 corporate-action-like jumps >10.1% flagged across tickers
  (dates listed per ticker in stage1_quality.json); kept, not adjusted,
  per SPEC §2. These will create some High-risk labels around split/bonus
  dates — a documented limitation to discuss at Stage 2/3.

## Next
Stage 2: feature engineering + risk labels + class-balance report.
