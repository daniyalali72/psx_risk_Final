"""Gate D API tests. httpx is not in requirements.txt, so no TestClient:
endpoint logic functions are tested directly, plus app import/route checks
(clean-clone behaviour: app imports without data/ or models/)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import api  # noqa: E402
from features import FEATURE_COLUMNS, add_features  # noqa: E402


def synthetic_prices(n=200):
    rng = np.random.default_rng(3)
    dates = pd.bdate_range("2023-01-02", periods=n)
    rows = []
    for ticker in ("AAA", "BBB"):
        close = 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, n))
        for d, c in zip(dates, close):
            rows.append({"date": d, "ticker": ticker, "open": c, "high": c * 1.01,
                         "low": c * 0.99, "close": c, "volume": 1000})
    return pd.DataFrame(rows), dates


@pytest.fixture(scope="module")
def trained():
    prices, dates = synthetic_prices()
    feats = add_features(prices)
    valid = feats[feats["feature_valid"]]
    X = valid[FEATURE_COLUMNS]
    y = np.random.default_rng(1).integers(0, 3, len(valid))
    model = RandomForestClassifier(n_estimators=10, random_state=42).fit(X, y)
    meta = {"features": FEATURE_COLUMNS}
    return prices, dates, model, meta


def test_app_imports_and_routes_exist():
    paths = {r.path for r in api.app.routes}
    assert {"/api/tickers", "/api/predict", "/api/history",
            "/api/predictions", "/api/board"} <= paths


def test_probabilities_sum_to_one(trained, tmp_path):
    prices, dates, model, meta = trained
    out = api.predict("AAA", dates[150].strftime("%Y-%m-%d"), prices, model,
                      meta, db_path=tmp_path / "p.sqlite3")
    assert abs(sum(out["probabilities"].values()) - 1.0) < 1e-9
    assert out["predicted_class"] in ("Low", "Medium", "High")
    assert out["actual_label"] in ("Low", "Medium", "High")


def test_invalid_ticker_and_date(trained):
    prices, dates, model, meta = trained
    with pytest.raises(HTTPException) as e:
        api.predict("ZZZ", "2023-06-01", prices, model, meta, db_path=None)
    assert e.value.status_code == 404
    with pytest.raises(HTTPException) as e:
        api.predict("AAA", "not-a-date", prices, model, meta, db_path=None)
    assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e:  # weekend: no session
        api.predict("AAA", "2023-01-07", prices, model, meta, db_path=None)
    assert e.value.status_code == 422


def test_warmup_returns_no_prediction(trained):
    prices, dates, model, meta = trained
    out = api.predict("AAA", dates[10].strftime("%Y-%m-%d"), prices, model,
                      meta, db_path=None)
    assert out["prediction"] is None
    assert "clean history" in out["message"]


def test_prediction_unchanged_if_later_rows_removed(trained):
    prices, dates, model, meta = trained
    d = dates[150].strftime("%Y-%m-%d")
    full = api.predict("AAA", d, prices, model, meta, db_path=None)
    truncated = prices[prices["date"] <= dates[150]]
    cut = api.predict("AAA", d, truncated, model, meta, db_path=None)
    assert full["probabilities"] == cut["probabilities"]
    assert cut["actual_label"] is None  # future unknown after truncation


def test_board_all_tickers_consistent_with_predict_and_not_logged(trained, tmp_path):
    prices, dates, model, meta = trained
    d = dates[150].strftime("%Y-%m-%d")
    out = api.board(prices, model, meta, d)
    assert out["date"] == d and {s["ticker"] for s in out["stocks"]} == {"AAA", "BBB"}
    single = api.predict("AAA", d, prices, model, meta, db_path=None)
    aaa = next(s for s in out["stocks"] if s["ticker"] == "AAA")
    assert aaa["prediction"] == single["predicted_class"]
    assert abs(sum(aaa["probabilities"].values()) - 1.0) < 1e-9
    assert len(aaa["spark"]) == 30 and aaa["change_1d_pct"] is not None
    # default date = latest; warm-up date gives a message instead of a rating
    assert api.board(prices, model, meta)["date"] == dates[-1].strftime("%Y-%m-%d")
    early = api.board(prices, model, meta, dates[10].strftime("%Y-%m-%d"))
    assert all(s["prediction"] is None and s["message"] for s in early["stocks"])
    with pytest.raises(HTTPException) as e:
        api.board(prices, model, meta, "2023-01-07")  # weekend
    assert e.value.status_code == 422


def test_board_unchanged_if_later_rows_removed(trained):
    prices, dates, model, meta = trained
    d = dates[150].strftime("%Y-%m-%d")
    full = api.board(prices, model, meta, d)
    cut = api.board(prices[prices["date"] <= dates[150]], model, meta, d)
    for a, b in zip(full["stocks"], cut["stocks"]):
        assert a["probabilities"] == b["probabilities"]


def test_history_saved_to_sqlite(trained, tmp_path):
    prices, dates, model, meta = trained
    db = tmp_path / "p.sqlite3"
    api.predict("BBB", dates[160].strftime("%Y-%m-%d"), prices, model, meta,
                db_path=db)
    rows = api.list_predictions(db_path=db)
    assert len(rows) == 1 and rows[0]["ticker"] == "BBB"
    assert abs(rows[0]["p_low"] + rows[0]["p_medium"] + rows[0]["p_high"]
               - 1.0) < 1e-9


def test_history_endpoint_shape(trained):
    prices, dates, model, meta = trained
    out = api.history("AAA", prices)
    assert out["ticker"] == "AAA" and len(out["rows"]) == len(dates)
    assert {"close", "sma5", "sma20", "sma50", "rsi_14", "volume"} <= \
        set(out["rows"][0])


# --- Split badge + training medians (Gate D fixes) ---
META_CUTOFFS = {"features": FEATURE_COLUMNS, "split_cutoffs": {
    "train": {"first_date": "2023-01-02", "last_date": "2023-05-22"},
    "validation": {"first_date": "2023-05-31", "last_date": "2023-07-14"},
    "test": {"first_date": "2023-07-24", "last_date": "2023-10-06"}}}


def test_split_for_date_badge_and_in_sample_warning():
    cases = {"2023-03-01": ("train", True), "2023-06-01": ("validation", True),
             "2023-08-01": ("test", False), "2023-05-25": ("embargo", False),
             "2020-01-01": ("outside", False)}
    for d, (split, in_sample) in cases.items():
        out = api.split_for_date(META_CUTOFFS, pd.Timestamp(d))
        assert out["split"] == split and out["in_sample"] is in_sample
        assert out["split_warning"]
    assert "NOT out-of-sample" in api.split_for_date(
        META_CUTOFFS, pd.Timestamp("2023-03-01"))["split_warning"]


def test_training_medians_use_train_rows_only(tmp_path, monkeypatch):
    rows = []
    for d, v in [("2023-01-03", 1.0), ("2023-02-01", 3.0),
                 ("2023-08-01", 1000.0)]:  # last row is test-era: excluded
        row = {"date": d}
        row.update({c: v for c in FEATURE_COLUMNS})
        rows.append(row)
    csv = tmp_path / "valid.csv"
    pd.DataFrame(rows).to_csv(csv, index=False)
    monkeypatch.setattr(api, "VALID_CSV", csv)
    api._cache.pop("medians", None)
    medians = api.feature_medians(META_CUTOFFS)
    assert all(v == 2.0 for v in medians.values())  # median(1,3), not 3.0
    api._cache.pop("medians", None)


def test_predict_payload_has_split_and_medians(trained):
    prices, dates, model, _ = trained
    out = api.predict("AAA", dates[150].strftime("%Y-%m-%d"), prices, model,
                      META_CUTOFFS, db_path=None)
    assert out["split"] in ("train", "validation", "test", "embargo", "outside")
    assert "in_sample" in out and out["split_warning"]
    for f in out["top_features"]:
        assert "training_median" in f
        assert abs(f["deviation_from_training_median"]
                   - (f["value"] - f["training_median"])) < 1e-12


# --- Real HTTP tests via FastAPI TestClient (httpx; approved by Danial) ---
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(api.app)


def test_http_index_and_predictions_endpoints():
    r = client.get("/")
    assert r.status_code == 200
    r = client.get("/api/predictions")
    assert r.status_code == 200 and "predictions" in r.json()


def test_http_data_endpoints_degrade_or_serve():
    # Clean clone: 503 with clear message. With data: 200. Never 500.
    for path in ("/api/tickers", "/api/history?ticker=OGDC",
                 "/api/predict?ticker=OGDC&date=2026-12-01"):
        r = client.get(path)
        assert r.status_code in (200, 404, 422, 503), (path, r.status_code)
        assert r.status_code != 500


def test_http_predict_probabilities_and_fields_when_data_present():
    r = client.get("/api/predict?ticker=OGDC&date=2026-12-01")
    if r.status_code == 503:
        pytest.skip("data/model absent (clean clone): graceful 503 verified")
    assert r.status_code == 200
    body = r.json()
    assert abs(sum(body["probabilities"].values()) - 1.0) < 1e-9
    # Split badge must agree with the live model's own metadata: the original
    # v1 models saw 2026-12-01 only as test (out-of-sample); an expanding-window
    # retrained version trained on it, so it must be reported in-sample.
    _, meta = api.load_model()
    expected = api.split_for_date(meta, pd.Timestamp("2026-12-01"))
    assert body["split"] == expected["split"]
    assert body["in_sample"] is expected["in_sample"]
    if "version" in meta:
        assert body["in_sample"] is True and body["split"] == "train"
    else:
        assert body["split"] == "test" and body["in_sample"] is False
    assert "not financial advice" in body["disclaimer"]
    assert all("training_median" in f for f in body["top_features"])


def test_http_invalid_requests_handled():
    r = client.get("/api/predict?ticker=ZZZZ&date=2026-12-01")
    assert r.status_code in (404, 503)
    r = client.get("/api/predict?ticker=OGDC&date=not-a-date")
    assert r.status_code in (422, 503)
    r = client.get("/api/history?ticker=ZZZZ")
    assert r.status_code in (404, 503)
