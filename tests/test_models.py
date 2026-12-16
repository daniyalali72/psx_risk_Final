"""Self-contained model tests: pass on a clean clone (no models/, no data/).

The tiny in-test models never skip. The saved-model check skips with a
clear message when the Gate C model files are absent (clean clone).
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from train import FEATURES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def synthetic(n=300, seed=42):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, len(FEATURES)))
    y = rng.integers(0, 3, size=n)
    return X, y


def test_scaler_mean_equals_train_mean():
    X, y = synthetic()
    X_train = X[:200]
    pipe = Pipeline([("scaler", StandardScaler()),
                     ("lr", LogisticRegression(max_iter=500))])
    pipe.fit(X_train, y[:200])
    assert np.allclose(pipe.named_steps["scaler"].mean_, X_train.mean(axis=0),
                       rtol=0, atol=1e-12)


def test_tiny_models_save_load_probabilities_sum_to_one(tmp_path):
    X, y = synthetic()
    models = {
        "lr": Pipeline([("scaler", StandardScaler()),
                        ("lr", LogisticRegression(max_iter=500))]),
        "rf": RandomForestClassifier(n_estimators=10, random_state=42),
    }
    for name, model in models.items():
        model.fit(X, y)
        path = tmp_path / f"{name}.joblib"
        joblib.dump(model, path)
        loaded = joblib.load(path)
        proba = loaded.predict_proba(X[:50])
        assert proba.shape == (50, 3)
        assert np.allclose(proba.sum(axis=1), 1.0, atol=1e-9)
        assert (proba >= 0).all() and (proba <= 1).all()


def test_saved_gate_c_models_if_present():
    paths = [ROOT / "models/logistic_regression.joblib",
             ROOT / "models/random_forest.joblib",
             ROOT / "models/metadata.json"]
    if not all(p.exists() for p in paths):
        pytest.skip("Gate C saved models not present (clean clone): "
                    "run src/train.py to create models/*.joblib + metadata.json")
    metadata = json.loads(paths[2].read_text())
    assert metadata["features"] == FEATURES
    X, _ = synthetic(n=50)
    import pandas as pd
    sample = pd.DataFrame(X, columns=FEATURES)
    for path in paths[:2]:
        proba = joblib.load(path).predict_proba(sample)
        assert proba.shape == (50, 3)
        assert np.allclose(proba.sum(axis=1), 1.0, atol=1e-9)
