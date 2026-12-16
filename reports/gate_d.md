# Gate D Report — Dashboard (local only, not pushed)

## What was built
- `src/api.py` (FastAPI): `GET /api/tickers`, `GET /api/predict?ticker=&date=`,
  `GET /api/history?ticker=`, `GET /api/predictions`. Serves the frontend.
- `frontend/index.html`, `frontend/app.js`, `frontend/style.css`: plain
  HTML/CSS/JS + Plotly (CDN). Ticker dropdown, date picker, predicted-class
  badge, 0-100% High-risk gauge, all three class probabilities, price chart
  with SMA5/20/50, RSI and volume subplots, top contributing features
  labelled "indicative, not causal", actual label beside prediction when
  the next 5 sessions are known, visible disclaimer (educational tool, not
  financial advice, project-defined labels, not official PSX ratings;
  market context is the equal-weight market proxy).
- SQLite prediction history at `data/predictions.sqlite3` (git-ignored).

## Design decisions
- Features for date t are recomputed with `features.add_features` on prices
  truncated to date <= t (all tickers, so the market proxy is correct);
  the actual label is computed separately by `labels.add_labels` and never
  enters features. A test proves the prediction is unchanged when later
  rows are removed.
- Warm-up dates or a corporate-action jump in the last 60 sessions
  (`feature_valid` false) return "not enough clean history" with no
  prediction. Unknown ticker -> 404; invalid/non-session date -> 422.
- Top features: RF impurity importance x |value - median in valid dataset|,
  labelled indicative, not causal. No SHAP (not in requirements.txt).
- httpx is not in requirements.txt, so API tests exercise endpoint logic
  functions directly plus app import/route checks instead of TestClient.
  No library was added.
- Clean clone: app imports/starts without data/ or models/; endpoints
  return 503 with reproduction instructions.
- Smoke check on real data: OGDC 2026-12-01 -> Low (P(High)=0.1396,
  actual label High); LUCK 2025-05-15 -> not enough clean history
  (jump in lookback). Prediction saved to SQLite.

## Plain-language explanation (student/diary analogy)
The dashboard is the student's report card window: pick a stock (subject)
and a date (diary page), and the student makes their guess using only diary
pages up to that day — later pages are physically removed before guessing,
which our truncation test proves. If the diary is too short or a page was
torn by a stock split, the student honestly says "not enough clean
history" instead of guessing. When the next five days are already known,
the real outcome is shown next to the guess so you can see hits and
misses. The gauge is just the student's confidence that the next week
brings a High-risk fall.

## Tests — full pytest -v (project directory)
```
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /home/hatch/workspace/psx-stock-risk-prediction/.venv/bin/python
cachedir: .pytest_cache
rootdir: /home/hatch/workspace/psx-stock-risk-prediction
plugins: anyio-4.16.0
collecting ... collected 24 items

tests/test_api.py::test_app_imports_and_routes_exist PASSED              [  4%]
tests/test_api.py::test_probabilities_sum_to_one PASSED                  [  8%]
tests/test_api.py::test_invalid_ticker_and_date PASSED                   [ 12%]
tests/test_api.py::test_warmup_returns_no_prediction PASSED              [ 16%]
tests/test_api.py::test_prediction_unchanged_if_later_rows_removed PASSED [ 20%]
tests/test_api.py::test_history_saved_to_sqlite PASSED                   [ 25%]
tests/test_api.py::test_history_endpoint_shape PASSED                    [ 29%]
tests/test_data_pipeline.py::test_sorts_ascending_from_newest_first PASSED [ 33%]
tests/test_data_pipeline.py::test_duplicates_and_invalid_removed PASSED  [ 37%]
tests/test_data_pipeline.py::test_corporate_action_jump_flagged_not_removed PASSED [ 41%]
tests/test_features.py::test_truncation_leakage PASSED                   [ 45%]
tests/test_features.py::test_per_ticker_isolation PASSED                 [ 50%]
tests/test_features.py::test_jump_in_lookback_invalidates_feature PASSED [ 54%]
tests/test_features.py::test_warmup_and_ratios_only PASSED               [ 58%]
tests/test_features.py::test_market_proxy_excludes_jump_ticker PASSED    [ 62%]
tests/test_labels.py::test_boundary_classification PASSED                [ 66%]
tests/test_labels.py::test_hand_built_labels PASSED                      [ 70%]
tests/test_labels.py::test_last_five_rows_no_label PASSED                [ 75%]
tests/test_labels.py::test_jump_in_label_window_invalidates PASSED       [ 79%]
tests/test_models.py::test_scaler_mean_equals_train_mean PASSED          [ 83%]
tests/test_models.py::test_tiny_models_save_load_probabilities_sum_to_one PASSED [ 87%]
tests/test_models.py::test_saved_gate_c_models_if_present PASSED         [ 91%]
tests/test_splits.py::test_split_dates_ordered_no_overlap PASSED         [ 95%]
tests/test_splits.py::test_embargo_at_least_five_sessions_each_side PASSED [100%]

============================= 24 passed in 15.49s ==============================
```

## Clean-clone simulation
Copied src/tests/docs/reports/frontend/README/AGENTS/requirements/.gitignore
to a temp dir (no data/, no models/) and ran pytest -v there:
```
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /home/hatch/workspace/psx-stock-risk-prediction/.venv/bin/python
cachedir: .pytest_cache
rootdir: /tmp/psx-clean2
plugins: anyio-4.16.0
collecting ... collected 19 items / 1 skipped

tests/test_api.py::test_app_imports_and_routes_exist PASSED              [  5%]
tests/test_api.py::test_probabilities_sum_to_one PASSED                  [ 10%]
tests/test_api.py::test_invalid_ticker_and_date PASSED                   [ 15%]
tests/test_api.py::test_warmup_returns_no_prediction PASSED              [ 21%]
tests/test_api.py::test_prediction_unchanged_if_later_rows_removed PASSED [ 26%]
tests/test_api.py::test_history_saved_to_sqlite PASSED                   [ 31%]
tests/test_api.py::test_history_endpoint_shape PASSED                    [ 36%]
tests/test_data_pipeline.py::test_sorts_ascending_from_newest_first PASSED [ 42%]
tests/test_data_pipeline.py::test_duplicates_and_invalid_removed PASSED  [ 47%]
tests/test_data_pipeline.py::test_corporate_action_jump_flagged_not_removed PASSED [ 52%]
tests/test_labels.py::test_boundary_classification PASSED                [ 57%]
tests/test_labels.py::test_hand_built_labels PASSED                      [ 63%]
tests/test_labels.py::test_last_five_rows_no_label PASSED                [ 68%]
tests/test_labels.py::test_jump_in_label_window_invalidates PASSED       [ 73%]
tests/test_models.py::test_scaler_mean_equals_train_mean PASSED          [ 78%]
tests/test_models.py::test_tiny_models_save_load_probabilities_sum_to_one PASSED [ 84%]
tests/test_models.py::test_saved_gate_c_models_if_present SKIPPED (G...) [ 89%]
tests/test_splits.py::test_split_dates_ordered_no_overlap PASSED         [ 94%]
tests/test_splits.py::test_embargo_at_least_five_sessions_each_side PASSED [100%]

======================== 18 passed, 2 skipped in 3.88s =========================
```

## Gate D fixes (2026-12-11, Danial's corrections)
1. `tests/test_features.py` is now fully self-contained (synthetic
   4-ticker data, no `data/` dependency, no module-level skip); its 5
   tests run on a clean clone. Previously the whole module skipped on a
   clean clone (5 tests not run) plus the saved-model check skipped,
   giving 19 passed / 2 skipped of 25 (module skip counts once).
2. Split badge: `/api/predict` returns `split`
   (train/validation/test/embargo/outside), `in_sample`, and
   `split_warning` from metadata cutoffs (`src/api.py: split_for_date`);
   frontend shows badge + bold in-sample warning ("NOT out-of-sample
   evidence") for train/validation dates.
3. Training-set medians: explanation medians computed from valid rows
   with date <= train last_date only (`feature_medians(meta)`); payload
   and UI show value, training median, and deviation. Tested
   (`test_training_medians_use_train_rows_only`).
4. httpx added to requirements.txt (Danial's explicit approval,
   2026-12-11) with real FastAPI TestClient HTTP tests in
   `tests/test_api.py`. These caught a real bug: `/api/history`
   returned 500 on NaN SMA values; fixed (NaN -> null).
5. Plotly vendored locally: `frontend/plotly.min.js` (v2.35.2, ~4.4 MB),
   index.html references `/static/plotly.min.js`, no CDN.

Project pytest: 32 passed. Clean clone: 30 passed, 2 skipped
(saved-model check + HTTP predict-fields check, both genuinely
requiring data/models, both with clear messages).
