from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from core.data import shot_features

# v1.1: a header from the same spot scores less often than a shot with the foot (evals/EVALUATION.md, section 6)
FEATURES = ["distance", "angle", "header"]
# The submitted v1.0 model, kept for scripts/compare_xg.py
FEATURES_V1 = ["distance", "angle"]
MODEL_PATH = Path("artifacts/xg_model.joblib")
METRICS_PATH = Path("artifacts/metrics.json")


def build_model():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def fit(shots, features=FEATURES):
    model = build_model()
    model.fit(shots[features], shots["is_goal"])
    return model


def model_features(model):
    """The columns the model was trained on, so a saved model and its features cannot drift apart."""
    return list(model.feature_names_in_)


def predict_xg(model, shots, features=None):
    return model.predict_proba(shots[features or model_features(model)])[:, 1]


def xg_for_position(model, x, y, header=0):
    distance, angle = shot_features(x, y)
    frame = pd.DataFrame({
        "distance": np.atleast_1d(distance),
        "angle": np.atleast_1d(angle),
        "header": np.atleast_1d(header),
    })
    return predict_xg(model, frame)
