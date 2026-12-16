"""Gate D — FastAPI dashboard backend.

Endpoints:
  GET /api/tickers
  GET /api/predict?ticker=OGDC&date=2026-12-01
  GET /api/history?ticker=OGDC
  GET /api/predictions

Features for a prediction date t are recomputed from prices with date <= t
only (all tickers, so the market proxy is correct), reusing features.py.
The actual label (when the next 5 sessions are known) is computed
separately via labels.py and shown beside the prediction; it never enters
the features. Top contributing features = RF impurity importance x
|feature value - TRAINING-set median of that feature| (medians computed
from valid rows with date <= train last_date in models/metadata.json only;
indicative, not causal). No SHAP (not in requirements.txt).
Every prediction also carries a split badge (train/validation/test/
embargo/outside, from metadata cutoffs) with an in-sample warning for
train/validation dates.

Clean-clone behaviour: if data/models are absent the app still imports and
starts; endpoints return 503 with a clear message.
Run: cd src && ../.venv/bin/uvicorn api:app --port 8000
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import FEATURE_COLUMNS, add_features, wilder_rsi  # noqa: E402
from labels import add_labels  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PRICES_CSV = ROOT / "data" / "processed" / "prices_clean.csv"
VALID_CSV = ROOT / "data" / "processed" / "dataset_valid.csv"
MODEL_PATH = ROOT / "models" / "random_forest.joblib"
META_PATH = ROOT / "models" / "metadata.json"
DB_PATH = ROOT / "data" / "predictions.sqlite3"
FRONTEND = ROOT / "frontend"
CLASS_NAMES = ["Low", "Medium", "High"]
DISCLAIMER = ("Educational risk-analysis tool, not financial advice. "
              "Labels are project-defined, not official PSX ratings.")

app = FastAPI(title="PSX Stock Risk Prediction (CS351)")

_cache: dict = {}


def load_prices() -> pd.DataFrame | None:
    if "prices" not in _cache:
        if not PRICES_CSV.exists():
            return None
        df = pd.read_csv(PRICES_CSV, parse_dates=["date"])
        _cache["prices"] = df.sort_values(["ticker", "date"]).reset_index(drop=True)
    return _cache["prices"]


def load_model():
    if "model" not in _cache:
        if not MODEL_PATH.exists() or not META_PATH.exists():
            return None, None
        import joblib
        _cache["model"] = joblib.load(MODEL_PATH)
        _cache["meta"] = json.loads(META_PATH.read_text())
    return _cache["model"], _cache["meta"]


def feature_medians(meta: dict | None = None) -> dict:
    """TRAINING-set medians: valid rows with date <= train last_date only
    (cutoff from models/metadata.json; never validation/test rows)."""
    if "medians" not in _cache:
        if VALID_CSV.exists():
            df = pd.read_csv(VALID_CSV, usecols=["date", *FEATURE_COLUMNS],
                             parse_dates=["date"])
            train_last = None
            if meta and meta.get("split_cutoffs", {}).get("train"):
                train_last = pd.Timestamp(
                    meta["split_cutoffs"]["train"]["last_date"])
            elif META_PATH.exists():
                m = json.loads(META_PATH.read_text())
                train_last = pd.Timestamp(
                    m["split_cutoffs"]["train"]["last_date"])
            if train_last is not None:
                df = df[df["date"] <= train_last]
            _cache["medians"] = df[FEATURE_COLUMNS].median().to_dict()
            _cache["medians_train_last"] = (
                str(train_last.date()) if train_last is not None else None)
        else:
            _cache["medians"] = {c: 0.0 for c in FEATURE_COLUMNS}
    return _cache["medians"]


def split_for_date(meta: dict | None, target: pd.Timestamp) -> dict:
    """Which split a date falls in, from metadata cutoffs. Dates in the
    embargo gaps between splits report 'embargo'; before train start or
    after test end report 'outside'. train/validation = in-sample."""
    cut = (meta or {}).get("split_cutoffs") or {}
    if not cut:
        return {"split": "unknown", "in_sample": None,
                "split_warning": "Split cutoffs unavailable (no metadata)."}
    ranges = {name: (pd.Timestamp(v["first_date"]),
                     pd.Timestamp(v["last_date"]))
              for name, v in cut.items()}
    for name, (first, last) in ranges.items():
        if first <= target <= last:
            in_sample = name in ("train", "validation")
            warning = (
                "In-sample date: the model was trained/tuned on this period, "
                "so this prediction is NOT out-of-sample evidence."
                if in_sample else
                "Test-period date: out-of-sample relative to training/tuning."
                if name == "test" else None)
            return {"split": name, "in_sample": in_sample,
                    "split_warning": warning}
    ordered = sorted(ranges.values())
    if ordered[0][0] < target < ordered[-1][1]:
        return {"split": "embargo", "in_sample": False,
                "split_warning": "Embargo-gap date: excluded from all "
                                 "splits; not used for training or tuning."}
    return {"split": "outside", "in_sample": False,
            "split_warning": "Outside the train/validation/test date "
                             "ranges; treat as unseen-period prediction."}


def init_db(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT, date TEXT, predicted_class TEXT,
            p_low REAL, p_medium REAL, p_high REAL,
            actual_label TEXT, created_at TEXT)""")


def save_prediction(row: dict, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with sqlite3.connect(db_path) as con:
        con.execute(
            "INSERT INTO predictions (ticker,date,predicted_class,p_low,"
            "p_medium,p_high,actual_label,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (row["ticker"], row["date"], row["predicted_class"],
             row["probabilities"]["Low"], row["probabilities"]["Medium"],
             row["probabilities"]["High"], row.get("actual_label"),
             datetime.now(timezone.utc).isoformat()))


def list_predictions(db_path: Path = DB_PATH, limit: int = 50) -> list[dict]:
    if not Path(db_path).exists():
        return []
    init_db(db_path)
    with sqlite3.connect(db_path) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT * FROM predictions ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
    return [dict(r) for r in rows]


def predict(ticker: str, date_str: str, prices: pd.DataFrame, model,
            meta: dict, db_path: Path | None = DB_PATH) -> dict:
    """Core prediction logic (testable without HTTP). Raises HTTPException
    with 404 unknown ticker, 422 bad/unavailable date."""
    ticker = ticker.upper()
    if ticker not in set(prices["ticker"].unique()):
        raise HTTPException(404, f"Unknown ticker: {ticker}")
    try:
        target = pd.Timestamp(date_str)
    except (ValueError, TypeError):
        raise HTTPException(422, f"Invalid date: {date_str!r} (use YYYY-MM-DD)")
    own = prices[(prices["ticker"] == ticker) & (prices["date"] <= target)]
    if own.empty or own["date"].max() != target:
        raise HTTPException(
            422, f"No trading session for {ticker} on {date_str}; "
                 "pick a date present in the data.")
    # Features from data up to and including t only (all tickers for proxy).
    truncated = prices[prices["date"] <= target]
    feats = add_features(truncated)
    row = feats[(feats["ticker"] == ticker) & (feats["date"] == target)]
    if row.empty or not bool(row.iloc[0]["feature_valid"]):
        return {"ticker": ticker, "date": date_str, "prediction": None,
                **split_for_date(meta, target),
                "message": "Not enough clean history for this date "
                           "(warm-up period or a corporate-action jump in "
                           "the last 60 sessions).",
                "disclaimer": DISCLAIMER}
    row = row.iloc[0]
    feature_order = meta["features"]
    X = pd.DataFrame([[row[c] for c in feature_order]], columns=feature_order)
    proba = model.predict_proba(X)[0]
    # Align to class order 0,1,2 via model.classes_
    probs = {CLASS_NAMES[int(c)]: float(p)
             for c, p in zip(model.classes_, proba)}
    for name in CLASS_NAMES:
        probs.setdefault(name, 0.0)
    predicted = max(probs, key=probs.get)
    medians = feature_medians(meta)
    importances = getattr(model, "feature_importances_", [0.0] * len(feature_order))
    contrib = sorted(
        ({"feature": c, "value": float(row[c]),
          "training_median": float(medians.get(c, 0.0)),
          "deviation_from_training_median": float(row[c] - medians.get(c, 0.0)),
          "contribution": float(imp * abs(row[c] - medians.get(c, 0.0)))}
         for c, imp in zip(feature_order, importances)),
        key=lambda d: d["contribution"], reverse=True)[:5]
    # Actual label if next 5 sessions are known (separate labels module).
    labelled = add_labels(prices[prices["ticker"] == ticker])
    lab = labelled[labelled["date"] == target]
    actual = None
    if not lab.empty and int(lab.iloc[0]["label"]) >= 0:
        actual = CLASS_NAMES[int(lab.iloc[0]["label"])]
    result = {"ticker": ticker, "date": date_str,
              "predicted_class": predicted,
              "probabilities": probs,
              "high_risk_percent": round(100 * probs["High"], 2),
              "actual_label": actual,
              "top_features": contrib,
              "top_features_note": "Indicative, not causal: impurity "
                                   "importance x |value - training-set median|.",
              **split_for_date(meta, target),
              "disclaimer": DISCLAIMER}
    if db_path is not None:
        save_prediction(result, db_path)
    return result


def history(ticker: str, prices: pd.DataFrame) -> dict:
    ticker = ticker.upper()
    g = prices[prices["ticker"] == ticker].sort_values("date").copy()
    if g.empty:
        raise HTTPException(404, f"Unknown ticker: {ticker}")
    for n in (5, 20, 50):
        g[f"sma{n}"] = g["close"].rolling(n).mean()
    g["rsi_14"] = wilder_rsi(g["close"], 14)
    cols = ["date", "close", "sma5", "sma20", "sma50", "rsi_14", "volume"]
    out = g[cols].copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    records = [{k: (None if isinstance(v, float) and pd.isna(v) else v)
                for k, v in rec.items()}
               for rec in out.to_dict("records")]
    return {"ticker": ticker, "rows": records}


def board(prices: pd.DataFrame, model, meta: dict,
          date_str: str | None = None) -> dict:
    """One-call overview of every ticker on one date (default: latest).
    Features use data up to and including that date only. Nothing is written
    to the prediction history."""
    if date_str:
        try:
            target = pd.Timestamp(date_str)
        except (ValueError, TypeError):
            raise HTTPException(422, f"Invalid date: {date_str!r} (use YYYY-MM-DD)")
        if target not in set(prices["date"]):
            raise HTTPException(422, f"No trading session on {date_str}.")
    else:
        target = prices["date"].max()
    truncated = prices[prices["date"] <= target]
    feats = add_features(truncated)
    order = meta["features"]
    stocks, batch, batch_idx = [], [], []
    for ticker, g in truncated.groupby("ticker"):
        g = g.sort_values("date")
        closes = g["close"].to_numpy()
        item = {"ticker": ticker, "date": g["date"].iloc[-1].strftime("%Y-%m-%d"),
                "close": float(closes[-1]),
                "change_1d_pct": (round(100 * (closes[-1] / closes[-2] - 1), 2)
                                  if len(closes) > 1 else None),
                "change_5d_pct": (round(100 * (closes[-1] / closes[-6] - 1), 2)
                                  if len(closes) > 5 else None),
                "spark": [round(float(c), 2) for c in closes[-30:]],
                "prediction": None, "message": None}
        row = feats[(feats["ticker"] == ticker) & (feats["date"] == target)]
        if g["date"].iloc[-1] != target:
            item["message"] = "No trading data for this stock on this date."
        elif row.empty or not bool(row.iloc[0]["feature_valid"]):
            item["message"] = ("No rating right now: either too little price history, or an "
                               "unusually big one-day price jump in the last ~60 trading days "
                               "(possibly a dividend or split) makes recent history unreliable.")
        else:
            batch.append([row.iloc[0][c] for c in order])
            batch_idx.append(len(stocks))
        stocks.append(item)
    if batch:
        proba = model.predict_proba(pd.DataFrame(batch, columns=order))
        for pos, p in zip(batch_idx, proba):
            probs = {CLASS_NAMES[int(c)]: float(v) for c, v in zip(model.classes_, p)}
            for name in CLASS_NAMES:
                probs.setdefault(name, 0.0)
            stocks[pos].update({
                "prediction": max(probs, key=probs.get), "probabilities": probs,
                "high_risk_percent": round(100 * probs["High"], 1)})
    trained_through = (meta.get("split_cutoffs") or {}).get("train", {}).get("last_date")
    return {"date": target.strftime("%Y-%m-%d"), "stocks": stocks,
            "model": {"version": meta.get("version", "v1"),
                      "learned_through": trained_through},
            **split_for_date(meta, target), "disclaimer": DISCLAIMER}


def _require_data():
    prices = load_prices()
    model, meta = load_model()
    if prices is None or model is None:
        raise HTTPException(
            503, "Data or model files are not present. Place raw CSVs in "
                 "data/raw/, run the pipeline and training (see README), "
                 "then restart.")
    return prices, model, meta


@app.get("/api/tickers")
def api_tickers():
    prices = load_prices()
    if prices is None:
        raise HTTPException(503, "Price data not present (see README).")
    return {"tickers": sorted(prices["ticker"].unique()),
            "date_min": prices["date"].min().strftime("%Y-%m-%d"),
            "date_max": prices["date"].max().strftime("%Y-%m-%d")}


@app.get("/api/predict")
def api_predict(ticker: str, date: str):
    prices, model, meta = _require_data()
    return predict(ticker, date, prices, model, meta)


@app.get("/api/board")
def api_board(date: str | None = None):
    prices, model, meta = _require_data()
    return board(prices, model, meta, date)


@app.get("/api/history")
def api_history(ticker: str):
    prices = load_prices()
    if prices is None:
        raise HTTPException(503, "Price data not present (see README).")
    return history(ticker, prices)


@app.get("/api/predictions")
def api_predictions(limit: int = 50):
    return {"predictions": list_predictions(limit=limit)}


@app.get("/")
def index():
    page = FRONTEND / "index.html"
    if page.exists():
        return FileResponse(page)
    return {"message": "PSX Stock Risk Prediction API. See /docs."}


if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
