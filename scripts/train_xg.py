import json

import joblib
import sklearn
from sklearn.model_selection import GroupShuffleSplit

from core.data import load_shots
from core.metrics import calibration_table, evaluate
from core.xg_model import FEATURES, METRICS_PATH, MODEL_PATH, fit, predict_xg


def main():
    shots = load_shots()
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(shots, groups=shots["match_id"]))
    train, test = shots.iloc[train_idx], shots.iloc[test_idx]

    model = fit(train)
    p = predict_xg(model, test)
    calib = calibration_table(test["is_goal"], p)

    result = {
        "model": "StandardScaler + LogisticRegression",
        "features": FEATURES,
        "split": "GroupShuffleSplit by match_id, test_size=0.2, random_state=42",
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "sklearn_version": sklearn.__version__,
        "test": evaluate(test["is_goal"], p),
        "calibration": calib.to_dict(orient="records"),
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"train: {len(train):,} shots | test: {len(test):,} shots")
    print(json.dumps(result["test"], indent=2))
    print(calib.to_string(index=False))


if __name__ == "__main__":
    main()
