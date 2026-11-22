import numpy as np
import pandas as pd

from core.data import shot_features
from core.xg_model import fit, xg_for_position


def test_penalty_spot_geometry():
    x = 100 - 11 * 100 / 105
    distance, angle = shot_features(x, 50)
    assert abs(float(distance) - 11.0) < 0.01
    assert abs(float(angle) - 2 * np.arctan(3.66 / 11)) < 0.001


def test_closer_central_shot_has_larger_angle():
    d_close, a_close = shot_features(94, 50)
    d_far, a_far = shot_features(70, 50)
    assert d_close < d_far
    assert a_close > a_far


def test_model_gives_higher_xg_to_closer_shots():
    rng = np.random.default_rng(0)
    x = rng.uniform(60, 100, 5000)
    y = rng.uniform(10, 90, 5000)
    distance, angle = shot_features(x, y)
    goals = rng.random(5000) < np.exp(-distance / 10) * 0.6
    frame = pd.DataFrame({"distance": distance, "angle": angle, "is_goal": goals.astype(int)})
    model = fit(frame)
    close = xg_for_position(model, 94, 50)[0]
    far = xg_for_position(model, 65, 50)[0]
    assert 0.0 <= far < close <= 1.0
