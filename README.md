# PSX Stock Risk Prediction — CS351 Semester Project

AI-Based Stock Risk Prediction and Early Warning System for the Pakistan
Stock Exchange (PSX). GIKI, CS351 Artificial Intelligence.

Team: Hamza Ijaz (2024207), Syed Muhammad Daniyal Ali (2024618),
Usman Musawar (2024655). Instructor: Dr. Muhammad Fawad Khan. TA: Ms. Noor Nayyer.

The system classifies near-term downside risk (Low / Medium / High, based on
maximum downside over the next 5 trading sessions) using Logistic Regression
(baseline) and Random Forest (main model), served through FastAPI with a
plain HTML/JS + Plotly dashboard. Educational tool only — not financial advice.

See `docs/SPEC.md` for the full specification and `AGENTS.md` for working rules.
Raw market data is not committed to this repository (see `.gitignore`).

## Reproduce

Raw market data and trained models are **not** in this repository
(`.gitignore` covers `data/raw/`, `data/processed/`, `models/`, `.venv/`).
Given the 15 raw ticker CSVs (OHLCV, one file per ticker, newest-first),
the full pipeline reproduces as follows:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p data/raw
# place the 15 raw ticker CSVs in data/raw/ (read-only; never edit them)

cd src
../.venv/bin/python data_pipeline.py   # -> data/processed/prices_clean.csv, reports/stage1_quality.json
../.venv/bin/python build_dataset.py   # -> data/processed/dataset_gate_b.csv + dataset_valid.csv, reports/gate_b.md
../.venv/bin/python train.py           # -> models/*.joblib + models/metadata.json, reports/gate_c_validation.json
../.venv/bin/python evaluate_test.py   # -> reports/gate_c_test.json (test set, evaluated once; refuses to overwrite)
cd ..
.venv/bin/python -m pytest tests -v    # full suite; on a clean clone some tests skip with clear messages
```

Notes:
- Scripts in `src/` import each other by bare module name, so run them
  from inside `src/` as shown.
- `train.py` uses only the train split for fitting and the validation
  split for hyperparameter choice (seed 42); `evaluate_test.py` is the
  only script that touches the test split, and only after models are frozen.
- Expected headline outputs (Gate C): validation macro-F1 and test
  macro-F1 per model are printed by `train.py` / `evaluate_test.py` and
  recorded in `reports/gate_c.md`.

## Keep data fresh

`psxdata` (in requirements.txt) scrapes daily OHLCV from dps.psx.com.pk, so
the prices can be refreshed without the original CSVs.

```bash
cd src
python refresh_data.py               # -> data/refreshed/*.csv + data/processed/*.csv (today's incomplete bar dropped)
```

`data/raw/` is never touched. Run `refresh_data.py --include-today` only
after the market has closed. Restart the dashboard server afterwards (it
keeps the prices in memory). Labels need 5 sessions to mature, so the newest
5 sessions per ticker have no answer yet. This updates the prices and the
clues only; it does not retrain the model.

## Run the dashboard (Gate D)

After reproducing the pipeline and training (models in `models/`, clean
prices in `data/processed/`):

```bash
cd src
../.venv/bin/uvicorn api:app --port 8000
# open http://127.0.0.1:8000/
```

The dashboard ("PSX Risk Watch") is plain HTML/CSS/JS + vendored Plotly in
`frontend/`: an overview of all stocks, a plain-English detail view, light/dark
theme, and a "look at a past day" picker. `GET /api/board` feeds the overview
in one call and does not write to the prediction history.

Endpoints: `GET /api/board`, `GET /api/tickers`, `GET /api/predict?ticker=OGDC&date=2026-12-01`,
`GET /api/history?ticker=OGDC`, `GET /api/predictions`.
Prediction history is stored in `data/predictions.sqlite3` (git-ignored).
If data/models are absent the app still starts and endpoints return 503.
Plotly is vendored locally (`frontend/plotly.min.js`, ~4.4 MB, no CDN).
`httpx` in requirements.txt (approved by Danial, 2026-12-11) enables the
real FastAPI TestClient HTTP tests in `tests/test_api.py`.
