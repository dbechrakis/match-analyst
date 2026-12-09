import pandas as pd

from core.match_stats import facts_to_text, match_facts

MATCH = pd.Series({
    "competition": "European_Championship",
    "date_utc": "2016-06-10 19:00:00",
    "home_team_id": 1, "away_team_id": 2, "home_score": 2, "away_score": 1,
})
TEAMS = {1: "Home FC", 2: "Away FC"}
PLAYERS = {11: "A. Striker", 12: "B. Winger", 21: "C. Forward"}


def _shots():
    return pd.DataFrame({
        "team_id": [1, 1, 1, 2],
        "player_id": [11, 11, 12, 21],
        "minute": [12.4, 57.0, 70.2, 30.9],
        "xg": [0.50, 0.25, 0.05, 0.10],
        "is_goal": [1, 0, 0, 0],
        "accurate": [True, True, False, False],
    })


def _events():
    # 3 home passes (2 accurate), 1 away pass (accurate), plus a non-pass event
    return pd.DataFrame({
        "team_id": [1, 1, 1, 2, 2],
        "event_id": [8, 8, 8, 8, 1],
        "accurate": [True, True, False, True, False],
    })


def test_match_facts_counts_and_score():
    f = match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS)
    assert (f["home"]["score"], f["away"]["score"]) == (2, 1)
    assert f["home"]["shots"] == 3 and f["home"]["on_target"] == 2
    assert f["home"]["xg"] == 0.80 and f["away"]["xg"] == 0.10
    assert f["home"]["passes"] == 3 and f["home"]["pass_accuracy"] == 67
    assert f["home"]["pass_share"] == 75 and f["away"]["pass_share"] == 25
    assert f["competition"] == "European Championship"
    assert f["date"] == "2016-06-10"


def test_top_chances_and_shooters_are_sorted_by_xg():
    f = match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS)
    assert [c["xg"] for c in f["top_chances"]] == [0.50, 0.25, 0.10]
    assert f["top_chances"][0]["player"] == "A. Striker" and f["top_chances"][0]["goal"] is True
    assert f["home"]["top_shooters"][0] == {"player": "A. Striker", "shots": 2, "xg": 0.75, "best": 0.50, "goals": 1}


def test_unknown_player_and_no_passes_do_not_crash():
    f = match_facts(MATCH, _shots(), _events().iloc[0:0], TEAMS, {})
    assert f["home"]["pass_share"] == 0 and f["home"]["pass_accuracy"] == 0
    assert f["top_chances"][0]["player"] == "Unknown"


def test_facts_text_contains_the_numbers_and_the_penalty_note():
    text = facts_to_text(match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS))
    assert "final score 2-1" in text
    assert "Home FC: 3 shots (2 on target), xG 0.80" in text
    assert "minute 12, Home FC, A. Striker, xG 0.50, goal" in text
    assert "penalties" in text


def test_differences_are_computed_in_code_and_written_with_a_sign():
    f = match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS)
    assert f["differences"] == {"xg": 0.70, "shots": 2, "on_target": 2, "passes": 2, "pass_share": 50}
    text = facts_to_text(f)
    assert ("Differences (Home FC minus Away FC): xG +0.70, shots +2, on target +2, passes +2, "
            "pass share +50 points") in text


def test_best_chance_is_stated_by_code_including_a_tie():
    f = match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS)
    assert "Best chance by xG: A. Striker (Home FC), minute 12, xG 0.50" in facts_to_text(f)
    tied = _shots().assign(xg=[0.50, 0.25, 0.05, 0.50])
    text = facts_to_text(match_facts(MATCH, tied, _events(), TEAMS, PLAYERS))
    assert ("Best chance by xG: a tie at xG 0.50 between A. Striker (Home FC, minute 12) "
            "and C. Forward (Away FC, minute 30)") in text


def test_goals_line_names_every_scorer_and_the_goals_outside_the_shots():
    shots = _shots().assign(is_goal=[1, 1, 0, 0])
    text = facts_to_text(match_facts(MATCH, shots, _events(), TEAMS, PLAYERS))
    assert ("Goals: Home FC 2 (A. Striker 2 goals (minutes 12, 57)), "
            "Away FC 1 (1 goal not in the shot data (penalty or own goal))") in text
    text = facts_to_text(match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS))
    assert "Goals: Home FC 2 (A. Striker minute 12; 1 goal not in the shot data (penalty or own goal))" in text
    goalless = MATCH.copy()
    goalless["home_score"] = goalless["away_score"] = 0
    text = facts_to_text(match_facts(goalless, _shots().assign(is_goal=0), _events(), TEAMS, PLAYERS))
    assert "Goals: Home FC 0, Away FC 0" in text


def test_shooter_line_says_total_xg_and_best_single_chance():
    text = facts_to_text(match_facts(MATCH, _shots(), _events(), TEAMS, PLAYERS))
    assert "- Home FC, A. Striker: 2 shots, total xG 0.75 (best single chance 0.50), goals 1" in text
    assert "- Away FC, C. Forward: 1 shot, xG 0.10, goals 0" in text
