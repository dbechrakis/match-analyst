import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score


def evaluate(y_true, p):
    y_true = np.asarray(y_true)
    p = np.asarray(p)
    base = float(np.mean(y_true))
    return {
        "n_shots": int(len(y_true)),
        "goal_rate": round(base, 4),
        "auc": round(float(roc_auc_score(y_true, p)), 4),
        "brier": round(float(brier_score_loss(y_true, p)), 4),
        "brier_baseline": round(float(brier_score_loss(y_true, np.full(len(y_true), base))), 4),
        "log_loss": round(float(log_loss(y_true, p)), 4),
        "predicted_goals": round(float(p.sum()), 1),
        "actual_goals": int(y_true.sum()),
    }


def calibration_table(y_true, p, bins=10):
    df = pd.DataFrame({"y": np.asarray(y_true), "p": np.asarray(p)})
    df["bin"] = pd.qcut(df["p"], bins, duplicates="drop")
    out = df.groupby("bin", observed=True).agg(
        n=("y", "size"),
        mean_predicted=("p", "mean"),
        observed_rate=("y", "mean"),
    )
    return out.reset_index(drop=True).round(4)
