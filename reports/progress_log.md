# Autonomous Mission Progress Log

## 2026-12-11 01:32 PKT — Mission start, Gate C verification
- Read AGENTS.md, docs/SPEC.md, reports/gate_b.md, reports/gate_c.md.
- Gate C already complete locally; test evaluated exactly once previously via
  src/evaluate_test.py (refuses overwrite). Test NOT re-run in this mission.
- reports/gate_c.md verified to contain: split/model tables, plain-language
  student/diary analogy, honest RF vs volatility/majority verdict, per-ticker
  test results, impurity+permutation importances, LR coefficients, full
  pytest -v pasted.
- Limitations section: class-regime differences ✓, ex-dividend drops <10.1% ✓,
  MEBL/SYS/LUCK gaps ✓, overlapping 5-day label windows — MISSING, added
  (report text only, no numbers changed).
- httpx not installed and not in requirements.txt → Gate D API tests will
  exercise endpoint logic functions directly + app import/route checks
  instead of TestClient. No library added.

## STOP-condition checks (values from reports/gate_c_test.json)
- Test macro-F1 max = RF 0.4389 (< 0.80) ✓ no leakage signal.
- High precision/recall: RF 0.3804/0.4157, LR 0.3533/0.5028 — not both >0.85 ✓.
- Test touched once (evaluate_test.py overwrite guard; disclosed in report) ✓.
- Split class minimum: test High 20.30% (all splits all classes >5%) ✓.
- No push planned; proposed list will exclude data/, models/, CSV/DB/model files ✓.
- RF 0.4389 vs volatility rule 0.4358 on test macro-F1 → no meaningful
  difference (wording corrected 2026-12-11; see entry below)
  (narrowly); STOP condition not triggered. No further tuning.
- Conclusion: no STOP condition triggered. Proceeding to Gate D.

## 2026-12-11 ~01:45 PKT — Gate D built (local only)
- src/api.py + frontend (index.html/app.js/style.css) + tests/test_api.py
  (7 tests). Smoke on real data OK (OGDC 2026-12-01 Low, P(High) 0.1396,
  actual High; LUCK post-jump date -> not enough clean history).
- README run commands added. reports/gate_d.md written with pytest -v.

## 2026-12-11 ~01:50 PKT — Gate E drafts + final verification
- reports/final_report_draft.md, reports/viva_questions.md (20 Q&A),
  reports/slides_outline.md (11 slides). Numbers copied from Gate B/C files.
- Project pytest: 24 passed. Clean-clone simulation: 18 passed, 2 skipped.
- No STOP condition triggered. Nothing committed or pushed.

## 2026-12-11 02:02 PKT — Danial's corrections applied
- Wording: RF vs volatility baseline now described everywhere as
  "no meaningful difference (0.4389 vs 0.4358)"; superiority claims
  removed from gate_c.md, final_report_draft.md, viva_questions.md,
  slides_outline.md, SPEC.md. No features/hyperparameters/thresholds
  changed.
- Date-block bootstrap: NOT computed. Per-row test predictions were
  never saved (only aggregates in reports/gate_c_test.json), so an
  interval would require re-scoring the test set, violating the
  test-once rule. Disclosed in gate_c.md; no significance claim made.
- gate_c.md: test prevalence context added next to High precision/
  recall and High PR-AUC vs 0.2030 baseline.
- Final report key finding + viva: "Random Forest is statistically
  indistinguishable from the simple volatility rule on this test
  period"; value framed as probability estimates, explanations,
  leakage-controlled pipeline.
- Stop rules and no-push rule unchanged. Nothing committed/pushed.

## 2026-12-11 ~02:05 PKT — Bootstrap authorised exception
- Danial explicitly authorised regenerating per-row test predictions from the
  FROZEN saved models solely to compute date-block bootstrap intervals
  (disclosed exception to test-once rule; analysis only, no tuning, no
  feature/hyperparameter/threshold/split changes, no decisions changed).
- src/bootstrap_ci.py regenerated predictions (saved to
  data/processed/test_predictions.csv, git-ignored) and verified point
  estimates identical to reports/gate_c_test.json (<1e-9) for all four
  models before computing intervals.
- Date-block bootstrap (357 test dates, 2,000 replicates, seed 42):
  RF 0.4389 [0.4205, 0.4573]; LR 0.4269 [0.4058, 0.4466];
  vol rule 0.4358 [0.4098, 0.4615]; RF-vol +0.0031 [-0.0222, +0.0274]
  includes zero. No superiority claimed. Results: reports/bootstrap_ci.json.
- gate_c.md, final_report_draft.md, viva_questions.md, slides_outline.md
  updated with disclosure + intervals. Nothing committed/pushed.

## 2026-12-11 ~04:58 PKT — Gate D fixes + wording (no push yet)
- Danial approved push of 24-file list (parent handles) and ordered
  Gate D fixes; httpx explicitly approved by Danial for requirements.txt.
- (1) test_features.py made self-contained synthetic; runs on clean
  clone. Previously: module-level skip (5 feature tests not run) +
  saved-model skip = 19 passed, 2 skipped of 25.
- (2) Split badge + in-sample warning in API + frontend, tested.
- (3) Explanation medians now training-set only (date <= train
  last_date), shown in payload/UI with deviation, tested.
- (4) httpx installed + requirements.txt; real TestClient tests added;
  caught /api/history 500 on NaN SMA values — fixed.
- (5) frontend/plotly.min.js vendored locally (v2.35.2, ~4.4 MB);
  index.html no longer uses CDN. Flagged for push awareness.
- Wording everywhere: "no statistically detectable difference
  (95% interval −0.022 to +0.027)"; grep-verified no remaining
  "no meaningful difference" / "statistically indistinguishable"
  outside this log's history.
- Limitation added (gate_c.md, final_report_draft.md): test period is
  a single period of 357 dates; may not generalise to other regimes.
- Gate E drafts complete and consistent; no tuning anywhere.
- Project pytest: 32 passed. Clean clone: 30 passed, 2 skipped
  (saved-model check; HTTP predict-fields check — both need data/models).
- Nothing committed/pushed by this agent; parent handles push.

## 2026-12-16 — Retraining policy decided (docs only)
- `psxdata` 1.2.0 (already installed) added to requirements.txt. Live fetch of
  OGDC returned sessions through 2026-12-16 (project data ends 2026-12-09).
  Not yet compared against raw CSVs; no data pulled into the project.
- Danial chose the expanding-window retraining approach. Recorded as SPEC
  section 12 and stages 6-8 in section 10.

## 2026-12-16 — Refresh + retrain built and run (Danial: "don't have to follow spec")
- data/, models/ were absent on this machine, so the full history was rebuilt
  from psxdata: 15 tickers, 2016-12-16..2026-12-15 (today's incomplete bar
  dropped), 37,134 clean rows, 14 jump flags (same as Stage 1 report), 35,283
  valid rows (labeled through 2026-12-08). Per ticker: 3 fewer sessions at the
  start and 4 more at the end vs the original CSVs (e.g. OGDC 2,478 vs 2,477).
  Original CSVs were not available, so row-level price agreement with them
  was NOT checked.
- New: src/refresh_data.py, src/retrain.py, src/compare_versions.py,
  tests/test_retrain.py (7 tests). tests/test_api.py split assertion made
  metadata-driven (v2 is in-sample on 2026-12-01 by construction).
- Trained v2 (expanding window; tuned on newest 15% of dates, refit on all
  valid rows) and promoted it to models/ (no prior live model existed here).
  Validation macro-F1 (tuned, train-only models): RF 0.4497, vol rule 0.4410,
  LR 0.4234. Validation was used for tuning, so this is not out-of-sample.
- compare_versions: no unseen labeled sessions yet; nothing to compare.
- Original v1 models/metrics (reports/gate_c*.md) were not regenerated or
  changed. 39 tests pass. Nothing committed/pushed.

## 2026-12-16 — Retraining code removed (owner's request)
- Removed src/retrain.py, src/compare_versions.py, tests/test_retrain.py
  (refresh tests kept as tests/test_refresh.py) and reports/version_comparison.json.
  Recoverable from git (commit 92cf7e8). src/refresh_data.py kept.
- Everything else unchanged. A "remove safe code" attempt (train.py,
  evaluate_test.py, bootstrap_ci.py, LR model) was fully reverted first.
- The live model in models/ (promoted v2, plus models/versions/ files) was left
  on disk as data; the app still serves it.

## 2026-12-16 — New frontend (Danial: "scrap the current front end")
- frontend/index.html, style.css, app.js fully rewritten (plain HTML/CSS/JS +
  vendored Plotly; no new libraries). Plain-language wording, light/dark
  theme, stock cards, detail drawer, past-day picker, mobile layout.
- New endpoint GET /api/board (src/api.py `board()`): all tickers for one
  date in one call; does not log to SQLite. 2 new tests in tests/test_api.py.
- Reliability wording in the UI follows reports/gate_c.md + bootstrap_ci.json
  (RF vs volatility rule: no detectable difference). No model changes.
