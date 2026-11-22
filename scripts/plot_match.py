import argparse
from pathlib import Path

import joblib

from core.charts import match_shots, shot_map, xg_timeline
from core.data import load_matches, load_shots, load_teams
from core.xg_model import MODEL_PATH

OUT = Path("docs/figures")


def main():
    parser = argparse.ArgumentParser(description="Render shot map and xG timeline for one match.")
    parser.add_argument("match_id", nargs="?", type=int, help="Wyscout match id (default: first match)")
    args = parser.parse_args()

    matches = load_matches()
    row = matches[matches["match_id"] == args.match_id].iloc[0] if args.match_id else matches.iloc[0]
    names = load_teams().set_index("team_id")["name"]
    home = (int(row["home_team_id"]), names[row["home_team_id"]])
    away = (int(row["away_team_id"]), names[row["away_team_id"]])

    model = joblib.load(MODEL_PATH)
    df = match_shots(load_shots(), int(row["match_id"]), model)

    OUT.mkdir(parents=True, exist_ok=True)
    stem = int(row["match_id"])
    shot_map(df, home, away).savefig(OUT / f"shot_map_{stem}.png", dpi=150, bbox_inches="tight")
    xg_timeline(df, home, away).savefig(OUT / f"xg_timeline_{stem}.png", dpi=150, bbox_inches="tight")
    print(f"{row['label']} | {len(df)} shots")
    print(f"saved to {OUT}/shot_map_{stem}.png and xg_timeline_{stem}.png")


if __name__ == "__main__":
    main()
