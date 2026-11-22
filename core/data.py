from pathlib import Path

import numpy as np
import pandas as pd

PROCESSED = Path("data/processed")
PITCH_LENGTH = 105.0
PITCH_WIDTH = 68.0
GOAL_WIDTH = 7.32
SHOT_EVENT_ID = 10


def load_events():
    return pd.read_parquet(PROCESSED / "events.parquet")


def load_matches():
    return pd.read_parquet(PROCESSED / "matches.parquet")


def load_teams():
    return pd.read_parquet(PROCESSED / "teams.parquet")


def load_players():
    return pd.read_parquet(PROCESSED / "players.parquet")


def shot_features(x, y):
    dx = (100.0 - np.asarray(x, dtype=float)) * PITCH_LENGTH / 100.0
    dy = (np.asarray(y, dtype=float) - 50.0) * PITCH_WIDTH / 100.0
    distance = np.hypot(dx, dy)
    angle = np.arctan2(GOAL_WIDTH * dx, dx**2 + dy**2 - (GOAL_WIDTH / 2) ** 2)
    return distance, angle


def load_shots():
    ev = load_events()
    shots = ev[ev["event_id"] == SHOT_EVENT_ID].dropna(subset=["x", "y"]).copy()
    shots["distance"], shots["angle"] = shot_features(shots["x"], shots["y"])
    shots["is_goal"] = shots["goal"].astype(int)
    return shots.reset_index(drop=True)
