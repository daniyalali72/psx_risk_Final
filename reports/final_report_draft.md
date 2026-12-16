# AI-Based Stock Risk Prediction and Early Warning System for the Pakistan Stock Exchange (PSX)

**CS351 – Artificial Intelligence, GIKI**
Team: Hamza Ijaz (2024207), Syed Muhammad Daniyal Ali (2024618),
Usman Musawar (2024655). Instructor: Dr. Muhammad Fawad Khan. TA: Ms. Noor Nayyer.

> Educational risk-analysis tool. This system does not provide buy/sell
> recommendations and is **not financial advice**. Risk labels are
> project-defined research labels, not official PSX ratings.

## 1. Introduction
PSX investors face sharp short-term declines that historical volatility alone
does not translate into a forward-looking risk estimate. This project
classifies near-term downside risk (Low/Medium/High) for 15 PSX stocks from
historical daily OHLCV data, estimates the probability of a High-risk outcome
over the next five trading sessions, and explains the main contributing
factors in a web dashboard.

## 2. Objectives and status
| Objective | Status |
|---|---|
| O1 Collect/organise OHLCV + KSE-100 | Done for 15 tickers (37,119 rows, 2016-12-13–2026-12-09). No verified KSE-100 file was found; an equal-weight **market proxy** replaced it (see §3). |
| O2 Features (returns, volatility, drawdown, MAs, RSI, volume) | Done — 17 ratio/return features, leakage-tested. |
| O3 Low/Medium/High labels from 5-session downside | Done — <2% / 2–<5% / ≥5%, boundary-tested. |
| O4 Logistic Regression vs Random Forest, chronological splits | Done — 70/15/15 by date, 5-session embargo each side. |
| O5 Macro-F1, High P/R, balanced accuracy, confusion matrix, PR-AUC | Done — test evaluated exactly once. |
| O6 Web dashboard with class, High-risk probability, factors | Done locally (FastAPI + plain HTML/JS + Plotly, SQLite history). |

## 3. Data
15 tickers: OGDC, PPL, POL, HBL, MEBL, UBL, MCB, LUCK, MLCF, DGKC, FFC,
EFERT, SYS, TRG, HUBC. 37,119 daily rows, 2016-12-13 to 2026-12-09, zero
duplicates/invalid/missing after cleaning. Raw files are newest-first and
read-only; the pipeline sorts ascending. **No verified KSE-100 file exists
in the project**, so market context is an equal-weight market proxy (mean
daily return across the 15 stocks, jump days excluded per ticker) — it is
never called KSE-100. Fourteen corporate-action-like jumps (>10.1% daily
move, mostly splits/bonus) are flagged; rows whose label window or 60-session
feature lookback contains a jump are marked invalid (1,847 excluded,
35,272 valid). Class balance after exclusions: Low 43.60%, Medium 33.67%,
High 22.72%.

## 4. Methodology
Label: drop = max(0, (Close_t − min Low over t+1..t+5)/Close_t);
Low <2%, Medium 2–<5%, High ≥5% (epsilon-guarded boundaries). Features use
only data up to t: returns (1/5/10/20), rolling volatility (5/10/20),
drawdown (20/60), close/SMA (5/20/50), Wilder RSI(14), volume ratio/change,
market-proxy return/volatility. Splits by unique dates: train
2017-03-06–2023-12-21 (24,647 rows), validation 2024-01-08–2025-06-17
(5,153), test 2025-07-02–2026-12-02 (5,203), 5-session embargo on either
side of each boundary (269 rows excluded). Models (seed 42): Logistic
Regression (StandardScaler on train only, class_weight balanced, C tuned on
validation → C=0.1); Random Forest (unscaled, balanced_subsample, grid →
depth 20, min_samples_leaf 5, max_features sqrt, 200 trees); baselines:
majority class and a vol_20 threshold rule (cuts 0.0176/0.0308 chosen
without test data). Hyperparameters chosen by validation macro-F1 only.

## 5. Results (test set, evaluated exactly once)
| Model | Macro-F1 | Balanced acc | High P | High R | High F1 | PR-AUC High |
|---|---:|---:|---:|---:|---:|---:|
| Majority | 0.2107 | 0.3333 | 0.0000 | 0.0000 | 0.0000 | n/a |
| Volatility rule | 0.4358 | 0.4322 | 0.3867 | 0.2973 | 0.3362 | n/a |
| Logistic Regression | 0.4269 | 0.4489 | 0.3533 | 0.5028 | 0.4150 | 0.3537 |
| Random Forest | 0.4389 | 0.4442 | 0.3804 | 0.4157 | 0.3973 | 0.3719 |

High prevalence in test: 20.30% (PR-AUC baseline). Validation macro-F1:
majority 0.2110, volatility 0.3959, LR 0.3793, RF 0.3982.
**Key finding:** Random Forest vs the simple volatility rule shows
no statistically detectable difference (95% interval −0.022 to +0.027) on this test period
(point estimates 0.4389 vs 0.4358 on test macro-F1), and the rule has
slightly higher High precision (0.3867 vs 0.3804); LR has the highest
High recall (0.5028). (Date-block bootstrap 95% interval for RF − volatility rule:
+0.0031 [−0.0222, +0.0274], 2,000 replicates over 357 test dates;
per-row predictions regenerated from frozen models under a disclosed
authorised exception, point estimates verified identical to the
original test run — see reports/gate_c.md.) Volatility
features (vol_20, mkt_vol_20, vol_10) dominate importance. The value
of the system is its probability estimates, explanations, and
leakage-controlled pipeline — not a macro-F1 advantage over a
one-feature rule. Full confusion matrices and per-ticker results:
reports/gate_c.md.

## 6. Dashboard
FastAPI endpoints (tickers, predict, history, predictions) + plain
HTML/CSS/JS/Plotly frontend: ticker/date selection, predicted class,
0–100% High-risk gauge, three class probabilities, price/SMA/RSI/volume
charts, top contributing features (indicative, not causal), actual label
when known, "not enough clean history" state, visible disclaimer, SQLite
prediction history. Features are recomputed from data up to the chosen date
only (truncation-tested).

## 7. Testing
24 tests pass in the project; clean-clone simulation 18 passed, 2 skipped
(clear messages). Mandatory tests: label boundaries, truncation/leakage,
per-ticker isolation, jump invalidation, market-proxy jump exclusion,
split order/embargo, scaler train-mean, model save/load probabilities,
API probability sum, invalid input, history persistence.

## 8. Limitations
Project-defined labels, not official ratings. Market proxy ≠ KSE-100.
Class mix drifts across regimes (High 23.74% train → 20.30% test), so test
performance may not hold in future regimes. Small ex-dividend drops under
10.1% remain in the data. MEBL/SYS/LUCK have missing-session gaps (2/2/5).
Overlapping 5-day label windows make neighbouring rows correlated. The test period is a single period of 357 dates (2025-07-02 to 2026-12-02); results may not generalise to other market regimes.
Probabilities are uncalibrated model estimates. Historical data only;
not financial advice.

## 9. Conclusion
A leakage-controlled pipeline and honest evaluation show near-term downside
risk is hard to predict: Random Forest vs the volatility rule shows
no statistically detectable difference (95% interval −0.022 to +0.027) on this test period
(point estimates 0.4389 vs 0.4358). The deliverable is a reproducible,
explainable early-warning prototype, not a trading system.
