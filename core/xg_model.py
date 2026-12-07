from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from core.data import shot_features

FEATURES = ["distance", "angle"]
# Experimental, for scripts/compare_xg.py only; the app keeps the two-feature model.
FEATURES_EXTENDED = ["distance", "angle", "header"]
MODEL_PATH = Path("artifacts/xg_model.joblib")
METRICS_PATH = Path("artifacts/metrics.json")


def build_model():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def fit(shots, features=FEATURES):
    model = build_model()
    model.fit(shots[features], shots["is_goal"])
    return model


def predict_xg(model, shots, features=FEATURES):
    return model.predict_proba(shots[features])[:, 1]


def xg_for_position(model, x, y):
    distance, angle = shot_features(x, y)
    frame = pd.DataFrame({"distance": np.atleast_1d(distance), "angle": np.atleast_1d(angle)})
    return model.predict_proba(frame[FEATURES])[:, 1]
