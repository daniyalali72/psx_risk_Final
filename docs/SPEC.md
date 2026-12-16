# SPEC — AI-Based Stock Risk Prediction and Early Warning System for PSX

Primary specification. Derived from the approved CS351 project proposal
(Hamza Ijaz 2024207, Syed Muhammad Daniyal Ali 2024618, Usman Musawar 2024655;
Instructor: Dr. Muhammad Fawad Khan; TA: Ms. Noor Nayyer) and AGENTS.md.
Where this spec and the proposal differ, the proposal wins unless Danial approves
the change. Frozen constants live in `src/config.py` and must not change without
Danial's approval.

## 1. Goal
Classify near-term downside risk (Low / Medium / High) for selected PSX stocks
from historical daily OHLCV data, estimate High-risk probability, and explain
the main contributing factors in a web dashboard. Educational tool only;
no buy/sell recommendations, no financial advice.

## 2. Data
- 15 PSX tickers with daily OHLCV history already held by the team:
  OGDC, PPL, POL, HBL, MEBL, UBL, MCB, LUCK, MLCF, DGKC, FFC, EFERT, SYS, TRG, HUBC.
- Raw CSVs in `data/raw/` are READ-ONLY. They are sorted newest-first;
  always sort ascending by date per ticker before any computation.
- No verified KSE-100 file exists. Nothing may be called "KSE-100".
  Market context uses a **market proxy**: equal-weighted mean daily return
  across the 15 tickers (and its rolling volatility), computed only from
  data up to date t, with any ticker's return set to missing on dates
  where it is jump-flagged (|daily return| > 10.1%) so corporate actions
  do not contaminate the proxy. If a verified KSE-100 file is later
  supplied, this section is revised with Danial's approval.
- Cleaning: parse dates, drop exact duplicates, flag invalid prices
  (non-positive OHLC, high < low), report missing values; never silently
  fabricate or fill prices. Corporate-action-like jumps (|daily return| >
  10.1%, config CORPORATE_ACTION_THRESHOLD) are flagged and reported,
  not adjusted, unless Danial approves a treatment.

## 3. Risk labels (answer key — only place future data is allowed)
Implemented Gate B (`src/labels.py`, separate from feature code).
For each ticker and date t:
- drop = max(0, (close_t − min(low_{t+1..t+5})) / close_t), horizon 5 sessions.
- Label: drop < 2% → Low (0); 2% ≤ drop < 5% → Medium (1); drop ≥ 5% → High (2).
  Boundary care: epsilon 1e-12 added before threshold comparison, so an
  exact 2%/5% drop is Medium/High (tested at the boundaries).
- Last 5 rows per ticker: label = −1 (no label).
- Every row is kept. `label_valid` = False if no label OR a flagged jump
  (|daily return| > 10.1%) falls inside t+1..t+5.

## 4. Features (clues — data up to and including t only)
Implemented Gate B (`src/features.py`). Ratios/returns only, never raw
price levels; backward-looking per ticker; no center=True.
- ret_1d/5d/10d/20d: close_t/close_{t−N} − 1.
- vol_5/10/20: std (ddof=1) of trailing N daily returns.
- drawdown_20/60: close_t / max(close_{t−N+1..t}) − 1.
- close_sma5/20/50: close_t / SMA_N(close) − 1.
- rsi_14: Wilder RSI(14), valid from session 15.
- volume_ratio_20: volume_t / mean(volume_{t−19..t});
  volume_change_5: volume_t/volume_{t−5} − 1.
- Market proxy: mkt_ret_1d (equal-weight mean ret_1d across tickers that
  date, excluding any ticker jump-flagged that date — its ret_1d is set
  to missing before averaging), mkt_vol_20 (trailing 20-date std of the
  cleaned mkt_ret_1d). Other tickers' rows on a jump date stay valid:
  `feature_valid` depends only on feature NaNs and the ticker's own
  jump-in-lookback.
- Maximum lookback 60 sessions (drawdown_60); warm-up = first 59 rows/ticker.
  `feature_valid` = False if any feature NaN or a flagged jump lies in
  [t−59, t]. `valid = label_valid & feature_valid`.
- Ticker identity is NOT a feature in the pooled model.
Gate B changes vs Stage 0 draft: windows standardised to 5/10/20 (was
5/10/21), drawdown 20/60 (was 63/21), SMA 5/20/50 (was 10/21/50),
range/log-volume/relative-strength features dropped, flag columns added.
Adding/removing features now needs Danial's approval.

## 5. Splits (no cheating)
- Chronological by calendar date, pooled across tickers.
- Fractions 70% train / 15% validation / 15% test (config SPLIT_FRACTIONS)
  of the unique calendar dates of valid rows, same cutoffs for all tickers,
  with 5 sessions removed on EITHER side of each boundary (Gate C
  interpretation) so label windows never overlap the next split.
  Embargoed rows belong to no split. Never shuffle.
- Scalers/resamplers fitted on train only. Class imbalance handled with
  class_weight='balanced' (documented), not synthetic resampling, unless
  Danial approves otherwise.

## 6. Models
- Baseline 1: majority class of train, always predicted (Gate C addition).
- Baseline 2: volatility rule on vol_20 with two cut points (train-quantile
  grid, chosen by validation macro-F1 only).
- Logistic Regression (multinomial, StandardScaler fit on train only,
  class_weight balanced, C tuned on validation macro-F1).
- Main model: Random Forest (unscaled, class_weight balanced_subsample),
  small grid over n_estimators/max_depth/min_samples_leaf/max_features,
  chosen by validation macro-F1 only, seed 42.
- Test set evaluated exactly once after freezing, from a separate script
  (src/evaluate_test.py) that refuses to overwrite its results file.
- No other model families without Danial's approval (proposal scope).

## 7. Evaluation (held-out test, reported honestly)
- Macro-F1, balanced accuracy, per-class precision/recall/F1,
  High-risk precision and recall (headline), confusion matrix,
  one-vs-rest PR-AUC per class where class support permits.
- Compare LR vs RF vs volatility baseline in one table.
- Report RF vs baselines with numbers; claim no superiority unless a
  difference exceeds a date-block bootstrap 95% interval on saved
  predictions. Small differences whose bootstrap interval includes zero are reported
  as "no statistically detectable difference" with the interval.

## 8. Application
- Backend: FastAPI (`src/api.py`): list tickers, latest prediction per
  ticker (class + class probabilities + High-risk %), history/indicators
  for charting, model metadata (trained-on dates, test metrics).
- Frontend: plain HTML/CSS/JavaScript + Plotly (no React): ticker selector,
  risk badge + probability meter, price chart, top contributing features
  (RF impurity importance globally; local explanation via feature values vs
  class-conditional medians, clearly labelled as such).
- SQLite stores prediction history (ticker, date, probabilities, model version).
- Trained model saved with joblib in `models/` (git-ignored), with a
  metadata JSON (features, split dates, metrics, seed).

## 9. Testing
pytest at every stage. Mandatory: label-logic tests (hand-computed cases),
leakage tests (features at t unchanged when future rows are altered),
split tests (chronology + embargo), data-cleaning tests, API smoke tests.

## 10. Stages (one at a time, Danial approves each gate)
0. Layout + this SPEC.  1. Data pipeline + quality report.
2. Features + labels + class balance.  3. Splits + baselines + Random Forest + evaluation.
4. API + dashboard + SQLite history.  5. Final report, presentation, demo rehearsal.
Each stage ends with tests run and a short report in `reports/`.
No commits/pushes without Danial's approval.
Extension after Stage 5 (policy in section 12; each stage still needs approval):
6. Data refresh (psxdata → separate updates folder, overlap check vs raw CSVs).
7. Prediction log with model version + live scorecard.
8. Versioned retraining (expanding window) + comparison report.

## 11. Limitations (to state in final report)
Project-defined labels (not official PSX ratings); historical data only,
market regimes change; corporate actions unadjusted; market proxy ≠ KSE-100;
probabilities are model estimates, not guarantees; not financial advice.
Small ex-dividend price drops below the 10.1% jump threshold are not
flagged, so they remain in the data and can contribute to features and
downside labels as if they were ordinary market moves.
MEBL, SYS and LUCK have missing-session gaps (longest gaps of 2, 2 and 5
sessions respectively versus the union trading calendar), so some of
their feature and label windows span slightly longer calendar periods
and skip sessions that other tickers traded.

## 12. Retraining policy (approved: expanding window)
STATUS (2026-12-16): the retraining code (`src/retrain.py`,
`src/compare_versions.py`) was REMOVED at the owner's request and is
recoverable from git history (commit 92cf7e8). Only `src/refresh_data.py`
(refresh into `data/refreshed/`) remains. The policy below is a design note
for if retraining is ever rebuilt, not current behaviour. The daily
prediction log and live scorecard were never built.
- Data source for new rows: the `psxdata` library (added to requirements.txt).
  Refreshed rows go to a separate folder (location to be approved in Stage 6);
  `data/raw/` stays read-only. New rows are checked against raw CSVs on
  overlapping dates before use, then sorted ascending per ticker.
- Models are versioned. v1 = the current frozen Gate C models; its split
  dates, thresholds (2% / 5%) and horizon (5 sessions) never change.
- Expanding window: each retrained version (v2, v3, ...) trains on ALL valid
  labeled rows from the first date up to its cutoff, so it is never smaller
  than the previous version. A rolling window (last N years) is NOT the
  default; it may be compared later as an optional setting, decided on
  validation or post-cutoff data, never on the already-used v1 test set.
- Same recipe every time: same features, labels, grids, class_weight
  handling, seed 42, scalers fit on train only, 5-session embargo at each
  boundary, tuning on validation macro-F1 only. Retrain cadence (monthly or
  quarterly) and validation-block size are set in Stage 8 with approval.
- Label maturity: labels need 5 more sessions, so the latest 5 rows per
  ticker are unlabeled and never used for training.
- Evaluation: a new version is scored only on sessions after its cutoff
  (plus embargo), against the live model and the volatility rule, with
  date-block bootstrap intervals. It replaces the live model only if the
  improvement exceeds that noise AND Danial approves; otherwise the live
  model stays. Every saved prediction records its model version.
- Retraining is a manual command that writes a report, never a silent job.
