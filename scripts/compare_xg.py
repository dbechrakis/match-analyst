"""Compare the app's xG model (distance, angle) with an experimental one that also knows headers.

Run inside the dev container:
    python -m scripts.compare_xg
Same match-level split as scripts/train_xg.py. Writes artifacts/xg_comparison.json. The app's model and
artifacts/metrics.json are not changed.
"""
import json
from pathlib import Path

from sklearn.model_selection import GroupShuffleSplit

from core.data import load_shots
from core.metrics import evaluate
from core.xg_model import FEATURES, FEATURES_EXTENDED, fit, predict_xg

OUT = Path("artifacts/xg_comparison.json")


def main():
    shots = load_shots()
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(shots, groups=shots["match_id"]))
    train, test = shots.iloc[train_idx], shots.iloc[test_idx]

    result = {
        "split": "GroupShuffleSplit by match_id, test_size=0.2, random_state=42",
        "header_share_test": round(float(test["header"].mean()), 4),
        "models": {},
    }
    for name, features in (("baseline", FEATURES), ("extended", FEATURES_EXTENDED)):
        model = fit(train, features)
        p = predict_xg(model, test, features)
        headers = test["header"] == 1
        result["models"][name] = {
            "features": features,
            "test": evaluate(test["is_goal"], p),
            "headers_only": evaluate(test.loc[headers, "is_goal"], p[headers.to_numpy()]),
        }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"{'model':<10} {'AUC':>7} {'Brier':>7} {'log loss':>9} {'headers: pred vs actual goals':>32}")
    for name, m in result["models"].items():
        t, h = m["test"], m["headers_only"]
        print(f"{name:<10} {t['auc']:>7} {t['brier']:>7} {t['log_loss']:>9} "
              f"{h['predicted_goals']:>20} vs {h['actual_goals']}")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
