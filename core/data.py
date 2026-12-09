import re
from pathlib import Path

import numpy as np
import pandas as pd

PROCESSED = Path("data/processed")
ESCAPED = re.compile(r"\\u([0-9a-fA-F]{4})")
PITCH_LENGTH = 105.0
PITCH_WIDTH = 68.0
GOAL_WIDTH = 7.32
SHOT_EVENT_ID = 10


def load_events():
    return pd.read_parquet(PROCESSED / "events.parquet")


def decode_escapes(text):
    """Wyscout stores some names with JSON escapes as literal text (e.g. 'L. San\\u00e9').
    Turn them into real characters ('L. Sané'); other text is left unchanged."""
    return ESCAPED.sub(lambda m: chr(int(m.group(1), 16)), text)


def load_matches():
    df = pd.read_parquet(PROCESSED / "matches.parquet")
    df["label"] = df["label"].map(decode_escapes)
    return df


def load_teams():
    df = pd.read_parquet(PROCESSED / "teams.parquet")
    df["name"] = df["name"].map(decode_escapes)
    return df


def load_players():
    df = pd.read_parquet(PROCESSED / "players.parquet")
    df["short_name"] = df["short_name"].map(decode_escapes)
    return df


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
    shots["header"] = shots["head_body"].astype(int)  # Wyscout tag 403: head or other body part (xG feature)
    return shots.reset_index(drop=True)
