import argparse

import joblib

from core.charts import match_shots
from core.data import load_events, load_matches, load_players, load_shots, load_teams
from core.match_stats import facts_to_text, match_facts
from core.xg_model import MODEL_PATH


def main():
    parser = argparse.ArgumentParser(description="Print the facts text the LLM receives for one match.")
    parser.add_argument("match_id", nargs="?", type=int, help="Wyscout match id (default: first match)")
    args = parser.parse_args()

    matches = load_matches()
    row = matches[matches["match_id"] == args.match_id].iloc[0] if args.match_id else matches.iloc[0]
    match_id = int(row["match_id"])

    events = load_events()
    events = events[events["match_id"] == match_id]
    shots = match_shots(load_shots(), match_id, joblib.load(MODEL_PATH))
    team_names = load_teams().set_index("team_id")["name"].to_dict()
    player_names = load_players().set_index("player_id")["short_name"].to_dict()

    text = facts_to_text(match_facts(row, shots, events, team_names, player_names))
    print(text)
    print(f"\n[{len(text)} characters, roughly {len(text) // 4} tokens]")


if __name__ == "__main__":
    main()
