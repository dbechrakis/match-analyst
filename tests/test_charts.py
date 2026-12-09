import numpy as np
import pandas as pd
import pytest

from core.charts import cumulative_xg, match_shots, shot_map, xg_timeline
from core.data import shot_features
from core.xg_model import FEATURES_V1, fit

HOME = (1, "Home FC")
AWAY = (2, "Away FC")


@pytest.fixture(scope="module")
def model():
    rng = np.random.default_rng(0)
    x = rng.uniform(60, 100, 2000)
    y = rng.uniform(10, 90, 2000)
    distance, angle = shot_features(x, y)
    goals = rng.random(2000) < np.exp(-distance / 10) * 0.6
    return fit(pd.DataFrame({"distance": distance, "angle": angle, "is_goal": goals.astype(int)}), FEATURES_V1)


@pytest.fixture
def shots():
    rows = [
        # match_id, team_id, minute, x, y, is_goal
        (10, 1, 12.0, 90, 50, 1),
        (10, 2, 30.0, 80, 30, 0),
        (10, 1, 70.0, 85, 60, 0),
        (10, 2, 95.5, 92, 45, 1),
        (11, 1, 5.0, 88, 50, 0),
    ]
    df = pd.DataFrame(rows, columns=["match_id", "team_id", "minute", "x", "y", "is_goal"])
    df["distance"], df["angle"] = shot_features(df["x"], df["y"])
    return df


def test_match_shots_filters_one_match_and_adds_xg(shots, model):
    df = match_shots(shots, 10, model)
    assert len(df) == 4
    assert set(df["match_id"]) == {10}
    assert df["xg"].between(0, 1).all()
    assert df["minute"].is_monotonic_increasing


def test_match_shots_unknown_match_is_empty(shots, model):
    df = match_shots(shots, 999, model)
    assert df.empty and "xg" in df.columns


def test_cumulative_xg_steps_and_end(shots, model):
    df = match_shots(shots, 10, model)
    minutes, values = cumulative_xg(df, 1, 100)
    assert minutes[0] == 0 and minutes[-1] == 100
    assert len(minutes) == len(values) == 4
    assert values[0] == 0
    assert values[-1] == pytest.approx(df.loc[df["team_id"] == 1, "xg"].sum())
    assert np.all(np.diff(values) >= 0)


def test_charts_build_for_match_and_for_empty(shots, model):
    for match_id in (10, 999):
        df = match_shots(shots, match_id, model)
        assert len(shot_map(df, HOME, AWAY).axes) == 1
        assert len(xg_timeline(df, HOME, AWAY).axes) == 1


def test_timeline_extends_past_90_for_late_shots(shots, model):
    df = match_shots(shots, 10, model)
    ax = xg_timeline(df, HOME, AWAY).axes[0]
    assert ax.get_xlim()[1] == 96
