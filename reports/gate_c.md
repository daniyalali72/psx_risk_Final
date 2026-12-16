# Gate C Report — Splits, Models & Evaluation

Date: 2026-12-10. Status: awaiting Danial's approval. No dashboard, no commit/push.
Seed 42 everywhere. Thresholds unchanged. Test set evaluated exactly once,
from `src/evaluate_test.py`, after models were frozen (it refuses to overwrite
`reports/gate_c_test.json`).

## Plain-language summary (student/diary analogy)
Train = the student's study years (2017–2023 diaries). Validation = a practice
exam (2024–mid-2025) used only to choose settings. Test = the final exam
(mid-2025–2026), sat exactly once, after everything was frozen. The embargo is
a blank week torn out on both sides of each boundary so no answer (the 5-day
label window) can leak from one period into the next. Four "students" sat the
exam: one who always answers "Low" (majority), one who only looks at how jumpy
the price has been (volatility rule), Logistic Regression, and Random Forest.

## Splits
Unique dates of valid rows split 70/15/15 by date; 5 sessions removed on
**either side** of each boundary (269 embargoed rows in two blocks, in no split).

| Split | First date | Last date | Rows | Low | Medium | High |
|---|---|---|---:|---:|---:|---:|
| train | 2017-03-06 | 2023-12-21 | 24,647 | 42.33% | 33.94% | 23.74% |
| validation | 2024-01-08 | 2025-06-17 | 5,153 | 46.30% | 32.76% | 20.94% |
| test | 2025-07-02 | 2026-12-02 | 5,203 | 46.20% | 33.50% | 20.30% |
| embargo (2 blocks) | 2023-12-22 | 2025-07-01 | 269 | 58.36% | 30.48% | 11.15% |

Class-mix comment: the mix shifts moderately between periods — High-risk
share falls from 23.74% (train) to 20.94% (validation) and 20.30% (test),
and Low rises from 42.33% to about 46%. That is a real regime difference
(later years were calmer on average), reported as-is, not corrected.

## Models & tuning (validation macro-F1 only)
- Majority baseline: always Low (train majority).
- Volatility rule: vol_20 < 0.0176 → Low,
  < 0.0308 → Medium, else High. Cut points from a
  train-quantile grid, chosen by validation macro-F1. PR-AUC n/a: the rule
  produces no class scores (vol_20 as a score is only meaningful for
  High-vs-rest, so reporting per-class PR-AUC would be misleading).
- Logistic Regression: StandardScaler fit on train only, class_weight
  balanced. Grid: C=0.001: 0.3673, C=0.01: 0.3769, C=0.1: 0.3793, C=1: 0.3790, C=10: 0.3786, C=100: 0.3786. Best C = 0.1 (all converged).
- Random Forest: unscaled, class_weight balanced_subsample, grid
  n_estimators=200 × max_depth [None,10,20] × min_samples_leaf [5,20] ×
  max_features [sqrt, None] = 12 combos. Best: max_depth=20,
  min_samples_leaf=5, max_features=sqrt (validation macro-F1
  0.3982).
- Saved: `models/logistic_regression.joblib` (pipeline incl. scaler),
  `models/random_forest.joblib`, `models/metadata.json` (features, cutoffs,
  embargo, seed, hyperparameters). models/ is git-ignored.

## Validation results (5,153 rows; High prevalence 20.94%)
| Model | Macro-F1 | Balanced acc | High precision | High recall | High F1 | PR-AUC Low | PR-AUC Med | PR-AUC High |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Majority baseline | 0.2110 | 0.3333 | 0.0000 | 0.0000 | 0.0000 | n/a | n/a | n/a |
| Volatility rule | 0.3959 | 0.3954 | 0.3282 | 0.2586 | 0.2893 | n/a | n/a | n/a |
| Logistic Regression | 0.3793 | 0.4022 | 0.2820 | 0.4717 | 0.3530 | 0.5427 | 0.3231 | 0.3035 |
| Random Forest | 0.3982 | 0.4048 | 0.3115 | 0.3957 | 0.3486 | 0.5402 | 0.3375 | 0.3242 |

PR-AUC baseline = class prevalence (Low 46.30%, Medium 32.76%, High 20.94%):
both ML models are above prevalence on every class. Majority baseline PR-AUC n/a
(no scores).

### Validation confusion matrices
**Majority baseline** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 2386 | 0 | 0 |
| Med | 1688 | 0 | 0 |
| High | 1079 | 0 | 0 |

**Volatility rule** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1145 | 939 | 302 |
| Med | 663 | 756 | 269 |
| High | 360 | 440 | 279 |

**Logistic Regression** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1308 | 398 | 680 |
| Med | 757 | 315 | 616 |
| High | 371 | 199 | 509 |

**Random Forest** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1261 | 629 | 496 |
| Med | 750 | 490 | 448 |
| High | 390 | 262 | 427 |

## Test results (5,203 rows, 2025-07-02 to 2026-12-02; High prevalence 20.30%)
| Model | Macro-F1 | Balanced acc | High precision | High recall | High F1 | PR-AUC Low | PR-AUC Med | PR-AUC High |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Majority baseline | 0.2107 | 0.3333 | 0.0000 | 0.0000 | 0.0000 | n/a | n/a | n/a |
| Volatility rule | 0.4358 | 0.4322 | 0.3867 | 0.2973 | 0.3362 | n/a | n/a | n/a |
| Logistic Regression | 0.4269 | 0.4489 | 0.3533 | 0.5028 | 0.4150 | 0.5787 | 0.3666 | 0.3537 |
| Random Forest | 0.4389 | 0.4442 | 0.3804 | 0.4157 | 0.3973 | 0.5987 | 0.3578 | 0.3719 |

PR-AUC baseline = prevalence (Low 46.20%, Medium 33.50%, High 20.30%).

**Prevalence context (test):** class prevalence is Low 46.20%, Medium
33.50%, High 20.30%. Against the High prevalence of 0.2030 (the chance
level for High precision and the PR-AUC baseline): Random Forest High
precision 0.3804 is about 1.87× prevalence and its High PR-AUC 0.3719
is about 1.83× the 0.2030 baseline; Logistic Regression High precision
0.3533 is about 1.74× prevalence and its High PR-AUC 0.3537 is about
1.74× baseline; the volatility rule's High precision 0.3867 is about
1.90× prevalence (no PR-AUC, no class scores). High recall (RF 0.4157,
LR 0.5028, rule 0.2973) is the share of actual High days caught.
Interpretation: all three carry real but modest signal above chance for
High-risk days — roughly double the base rate when they flag High — not
strong discrimination.

### Test confusion matrices
**Majority baseline** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 2404 | 0 | 0 |
| Med | 1743 | 0 | 0 |
| High | 1056 | 0 | 0 |

**Volatility rule** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1408 | 736 | 260 |
| Med | 784 | 721 | 238 |
| High | 288 | 454 | 314 |

**Logistic Regression** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1506 | 383 | 515 |
| Med | 907 | 379 | 457 |
| High | 374 | 151 | 531 |

**Random Forest** (rows=actual Low/Med/High, cols=predicted):

| | Low | Med | High |
|---|---:|---:|---:|
| Low | 1484 | 556 | 364 |
| Med | 870 | 522 | 351 |
| High | 317 | 300 | 439 |

### Honest verdict
Random Forest vs the volatility baseline: **no statistically detectable difference (95% interval −0.022 to +0.027)**
on test macro-F1 (point estimates 0.4389 vs 0.4358), and the
volatility rule has slightly higher High-risk precision (0.3867 vs
0.3804). No superiority is claimed. (Both
are far above the majority baseline, 0.2107.) Random Forest catches
more real High-risk days than the rule (recall 0.4157 vs 0.2973), and
Logistic Regression catches the most (recall 0.5028) at lower
precision; these are descriptive differences, not claimed superiority.
Nobody is "good" in an absolute sense — macro-F1 ≈ 0.44 means
near-term downside risk is genuinely hard to predict from these
features; that is the honest result. The value of the system is its
probability estimates, explanations, and leakage-controlled pipeline,
not a macro-F1 advantage over a one-feature rule.

**Bootstrap intervals — authorised exception, disclosed:** per-row
test predictions were not saved by the original one-time evaluation
(only aggregate metrics in `reports/gate_c_test.json`). On
2026-12-11 Danial explicitly authorised regenerating them from the
frozen saved models solely for interval analysis. Regenerated point
estimates were verified identical to the original test run (macro-F1
and High precision/recall match to <1e-9 for all four models) before
any interval was computed. No tuning, feature, hyperparameter,
threshold or split changes were made, and no decisions changed based
on the intervals. This is a disclosed exception to the test-once
rule, for analysis of existing models only (`src/bootstrap_ci.py`,
results in `reports/bootstrap_ci.json`).

Date-block bootstrap (resample 357 unique test dates with
replacement, 2,000 replicates, seed 42), macro-F1:

| Model | Point | 95% interval |
|---|---:|---|
| Random Forest | 0.4389 | [0.4205, 0.4573] |
| Logistic Regression | 0.4269 | [0.4058, 0.4466] |
| Volatility rule | 0.4358 | [0.4098, 0.4615] |

Pairwise differences (95% interval): RF − volatility rule
+0.0031 [−0.0222, +0.0274]; RF − LR +0.0120 [−0.0051, +0.0315];
LR − volatility rule −0.0089 [−0.0381, +0.0182]. **Every difference
interval includes zero**, so no superiority is claimed for any pair:
Random Forest vs the volatility baseline shows no statistically detectable difference (95% interval −0.022 to +0.027)
(point estimates 0.4389 vs 0.4358) on this test period.

### Test results per ticker
| Ticker | n | High % | LR macro-F1 | LR High recall | RF macro-F1 | RF High recall |
|---|---:|---:|---:|---:|---:|---:|
| DGKC | 357 | 28.6% | 0.3386 | 0.6078 | 0.3611 | 0.5000 |
| EFERT | 357 | 14.0% | 0.2991 | 0.1000 | 0.3638 | 0.0600 |
| FFC | 357 | 9.8% | 0.4360 | 0.5429 | 0.4656 | 0.4000 |
| HBL | 357 | 21.6% | 0.4535 | 0.5714 | 0.4077 | 0.3247 |
| HUBC | 357 | 15.7% | 0.4289 | 0.3571 | 0.4198 | 0.3929 |
| LUCK | 340 | 20.3% | 0.4366 | 0.4638 | 0.3942 | 0.3333 |
| MCB | 357 | 12.6% | 0.3999 | 0.2222 | 0.4317 | 0.2222 |
| MEBL | 357 | 17.9% | 0.4190 | 0.3281 | 0.4331 | 0.3906 |
| MLCF | 357 | 33.1% | 0.3333 | 0.6695 | 0.3741 | 0.5169 |
| OGDC | 357 | 16.2% | 0.3934 | 0.3103 | 0.4420 | 0.3276 |
| POL | 315 | 5.7% | 0.4223 | 0.2778 | 0.4013 | 0.2222 |
| PPL | 357 | 25.2% | 0.4062 | 0.4778 | 0.4564 | 0.4222 |
| SYS | 317 | 24.0% | 0.4122 | 0.4079 | 0.4180 | 0.4474 |
| TRG | 357 | 31.7% | 0.3011 | 0.8496 | 0.3590 | 0.6372 |
| UBL | 304 | 28.0% | 0.4519 | 0.5412 | 0.4756 | 0.4471 |

## Feature importance
Random Forest impurity importance and permutation importance on validation
(macro-F1 drop, 5 repeats, seed 42):

| Feature | Impurity | Permutation (val) |
|---|---:|---:|
| vol_20 | 0.0864 | 0.0325 ± 0.0052 |
| mkt_vol_20 | 0.0766 | 0.0086 ± 0.0021 |
| vol_10 | 0.0752 | 0.0069 ± 0.0025 |
| drawdown_60 | 0.0669 | 0.0074 ± 0.0028 |
| vol_5 | 0.0660 | 0.0069 ± 0.0036 |
| close_sma50 | 0.0618 | 0.0083 ± 0.0026 |
| ret_10d | 0.0557 | 0.0067 ± 0.0021 |
| ret_20d | 0.0556 | 0.0083 ± 0.0054 |
| mkt_ret_1d | 0.0545 | 0.0056 ± 0.0014 |
| close_sma20 | 0.0529 | 0.0071 ± 0.0017 |
| rsi_14 | 0.0520 | 0.0015 ± 0.0013 |
| ret_5d | 0.0517 | -0.0021 ± 0.0014 |
| drawdown_20 | 0.0509 | 0.0011 ± 0.0013 |
| close_sma5 | 0.0496 | 0.0024 ± 0.0011 |
| ret_1d | 0.0491 | -0.0002 ± 0.0014 |
| volume_ratio_20 | 0.0482 | 0.0038 ± 0.0008 |
| volume_change_5 | 0.0469 | 0.0032 ± 0.0013 |

Volatility features (vol_20, mkt_vol_20, vol_10) dominate both measures —
consistent with the volatility rule being a strong baseline.

### Logistic Regression coefficients (scaled features)
| Feature | Low | Medium | High |
|---|---:|---:|---:|
| ret_1d | +0.079 | -0.048 | -0.031 |
| ret_5d | +0.064 | -0.040 | -0.024 |
| ret_10d | +0.084 | +0.052 | -0.137 |
| ret_20d | +0.073 | -0.063 | -0.009 |
| vol_5 | -0.056 | +0.016 | +0.041 |
| vol_10 | -0.091 | +0.020 | +0.071 |
| vol_20 | -0.066 | -0.115 | +0.180 |
| drawdown_20 | +0.035 | +0.024 | -0.059 |
| drawdown_60 | +0.216 | -0.005 | -0.211 |
| close_sma5 | -0.097 | +0.074 | +0.023 |
| close_sma20 | -0.177 | +0.004 | +0.174 |
| close_sma50 | -0.181 | +0.038 | +0.142 |
| rsi_14 | +0.080 | -0.028 | -0.052 |
| volume_ratio_20 | -0.011 | -0.022 | +0.033 |
| volume_change_5 | -0.006 | +0.019 | -0.013 |
| mkt_ret_1d | +0.053 | +0.019 | -0.072 |
| mkt_vol_20 | +0.080 | +0.030 | -0.110 |

## Tests
Full `pytest -v` output (project directory, final run):

```
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /home/hatch/workspace/psx-stock-risk-prediction/.venv/bin/python
cachedir: .pytest_cache
rootdir: /home/hatch/workspace/psx-stock-risk-prediction
plugins: anyio-4.16.0
collecting ... collected 17 items

tests/test_data_pipeline.py::test_sorts_ascending_from_newest_first PASSED [  5%]
tests/test_data_pipeline.py::test_duplicates_and_invalid_removed PASSED  [ 11%]
tests/test_data_pipeline.py::test_corporate_action_jump_flagged_not_removed PASSED [ 17%]
tests/test_features.py::test_truncation_leakage PASSED                   [ 23%]
tests/test_features.py::test_per_ticker_isolation PASSED                 [ 29%]
tests/test_features.py::test_jump_in_lookback_invalidates_feature PASSED [ 35%]
tests/test_features.py::test_warmup_and_ratios_only PASSED               [ 41%]
tests/test_features.py::test_market_proxy_excludes_jump_ticker PASSED    [ 47%]
tests/test_labels.py::test_boundary_classification PASSED                [ 52%]
tests/test_labels.py::test_hand_built_labels PASSED                      [ 58%]
tests/test_labels.py::test_last_five_rows_no_label PASSED                [ 64%]
tests/test_labels.py::test_jump_in_label_window_invalidates PASSED       [ 70%]
tests/test_models.py::test_scaler_mean_equals_train_mean PASSED          [ 76%]
tests/test_models.py::test_tiny_models_save_load_probabilities_sum_to_one PASSED [ 82%]
tests/test_models.py::test_saved_gate_c_models_if_present PASSED         [ 88%]
tests/test_splits.py::test_split_dates_ordered_no_overlap PASSED         [ 94%]
tests/test_splits.py::test_embargo_at_least_five_sessions_each_side PASSED [100%]

============================== 17 passed in 8.32s ==============================
```

Clean-clone check: copied src/, tests/, docs/, reports/, README, AGENTS,
requirements, .gitignore to a temp dir without data/ or models/ and ran
pytest there: **11 passed, 2 skipped** — skips are the feature tests
(need data/processed/prices_clean.csv) and the saved-model check
(need models/*.joblib), each with a clear message. Model/split tests are
self-contained on synthetic data.

## Reproducibility
README "Reproduce" section gives exact steps. Imports across src/ checked
against requirements.txt: pandas, numpy, scikit-learn, joblib are imported
and listed; matplotlib/plotly/fastapi/uvicorn/pytest are listed for later
gates/tests. No missing dependency, no new library added.

## Limitations (carried forward)
Project-defined labels, not official PSX ratings. Market proxy is not
KSE-100. Small ex-dividend drops below 10.1% remain in the data. MEBL/SYS/LUCK
missing-session gaps. Class mix drifts over time (regime change), so test
performance may not hold in future regimes. Probabilities are model
estimates, not guarantees; not financial advice. Neighbouring rows have overlapping 5-day label windows, so their labels are correlated and rows are not fully independent observations. The test period is a single period of 357 dates (2025-07-02 to 2026-12-02); results may not generalise to other market regimes.
