import json
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")

PERIOD_BASE = {"1H": 0, "2H": 45, "E1": 90, "E2": 105, "P": 120}
TAGS = {
    101: "goal",
    102: "own_goal",
    1801: "accurate",
    2101: "blocked",
    401: "left_foot",
    402: "right_foot",
    403: "head_body",
    1701: "red",
    1702: "yellow",
    1703: "second_yellow",
}
BASE_COLS = [
    "match_id", "team_id", "player_id", "event_id", "sub_event_id",
    "period", "minute", "x", "y", "x_end", "y_end",
]


def slim_events(path):
    competition = path.stem.replace("events_", "")
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for e in raw:
        tags = {t["id"] for t in e["tags"]}
        pos = e["positions"]
        x, y = (pos[0]["x"], pos[0]["y"]) if len(pos) > 0 else (None, None)
        xe, ye = (pos[1]["x"], pos[1]["y"]) if len(pos) > 1 else (None, None)
        sub = e["subEventId"]
        sub = int(sub) if sub != "" else 0
        rows.append((
            e["matchId"], e["teamId"], e["playerId"], e["eventId"], sub,
            e["matchPeriod"], PERIOD_BASE[e["matchPeriod"]] + e["eventSec"] / 60,
            x, y, xe, ye,
            *[tag in tags for tag in TAGS],
        ))
    df = pd.DataFrame(rows, columns=BASE_COLS + list(TAGS.values()))
    df["competition"] = competition
    return df


def build_events():
    frames = []
    for path in sorted(RAW.glob("events_*.json")):
        df = slim_events(path)
        print(f"{path.name}: {len(df):,} events")
        frames.append(df)
    ev = pd.concat(frames, ignore_index=True)
    for col in ["match_id", "team_id", "player_id"]:
        ev[col] = ev[col].astype("int32")
    for col in ["event_id", "sub_event_id"]:
        ev[col] = ev[col].astype("int16")
    for col in ["minute", "x", "y", "x_end", "y_end"]:
        ev[col] = ev[col].astype("float32")
    for col in ["period", "competition"]:
        ev[col] = ev[col].astype("category")
    ev = ev.sort_values(["match_id", "minute"], kind="stable").reset_index(drop=True)
    ev.to_parquet(OUT / "events.parquet", compression="zstd", index=False)
    return ev


def build_matches():
    rows = []
    for path in sorted(RAW.glob("matches_*.json")):
        competition = path.stem.replace("matches_", "")
        for m in json.loads(path.read_text(encoding="utf-8")):
            sides = {v["side"]: (int(k), v["score"]) for k, v in m["teamsData"].items()}
            rows.append({
                "match_id": m["wyId"],
                "competition": competition,
                "date_utc": m["dateutc"],
                "gameweek": m["gameweek"],
                "home_team_id": sides["home"][0],
                "away_team_id": sides["away"][0],
                "home_score": sides["home"][1],
                "away_score": sides["away"][1],
                "label": m["label"],
            })
    df = pd.DataFrame(rows).sort_values("match_id").reset_index(drop=True)
    df.to_parquet(OUT / "matches.parquet", compression="zstd", index=False)
    return df


def build_teams_players():
    teams = json.loads((RAW / "teams.json").read_text(encoding="utf-8"))
    pd.DataFrame(
        [{"team_id": t["wyId"], "name": t["name"], "type": t["type"]} for t in teams]
    ).to_parquet(OUT / "teams.parquet", compression="zstd", index=False)
    players = json.loads((RAW / "players.json").read_text(encoding="utf-8"))
    pd.DataFrame(
        [
            {
                "player_id": p["wyId"],
                "short_name": p["shortName"],
                "role": p["role"]["code2"],
            }
            for p in players
        ]
    ).to_parquet(OUT / "players.parquet", compression="zstd", index=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ev = build_events()
    matches = build_matches()
    build_teams_players()
    print(f"events: {len(ev):,} | matches: {len(matches):,} | shots: {(ev.event_id == 10).sum():,}")
    for p in sorted(OUT.glob("*.parquet")):
        print(f"{p.name}: {p.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
