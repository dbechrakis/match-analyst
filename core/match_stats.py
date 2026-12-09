PASS_EVENT_ID = 8
UNKNOWN = "Unknown"


def _team_stats(team_id, shots, events):
    team_shots = shots[shots["team_id"] == team_id]
    passes = events[(events["team_id"] == team_id) & (events["event_id"] == PASS_EVENT_ID)]
    return {
        "shots": int(len(team_shots)),
        "on_target": int(team_shots["accurate"].sum()),
        "xg": round(float(team_shots["xg"].sum()), 2),
        "passes": int(len(passes)),
        "pass_accuracy": int(round(100 * passes["accurate"].mean())) if len(passes) else 0,
    }


def _top_shooters(team_id, shots, player_names, n=2):
    team_shots = shots[shots["team_id"] == team_id]
    if team_shots.empty:
        return []
    grouped = team_shots.groupby("player_id").agg(
        shots=("xg", "size"), xg=("xg", "sum"), best=("xg", "max"), goals=("is_goal", "sum")
    )
    top = grouped.sort_values("xg", ascending=False).head(n)
    return [
        {
            "player": player_names.get(pid, UNKNOWN),
            "shots": int(row["shots"]),
            "xg": round(float(row["xg"]), 2),
            "best": round(float(row["best"]), 2),
            "goals": int(row["goals"]),
        }
        for pid, row in top.iterrows()
    ]


def _scorers(team_id, shots, player_names):
    """[(player, [minutes])] for every goal scored from a shot, in the order of the first goal."""
    goals = shots[(shots["team_id"] == team_id) & (shots["is_goal"] == 1)].sort_values("minute", kind="stable")
    scorers = {}
    for _, row in goals.iterrows():
        scorers.setdefault(player_names.get(int(row["player_id"]), UNKNOWN), []).append(int(row["minute"]))
    return list(scorers.items())


def _goals_text(side):
    parts = []
    for player, minutes in side["scorers"]:
        if len(minutes) == 1:
            parts.append(f"{player} minute {minutes[0]}")
        else:
            parts.append(f"{player} {len(minutes)} goals (minutes {', '.join(map(str, minutes))})")
    if side["goals_outside_shots"]:
        n = side["goals_outside_shots"]
        parts.append(f"{n} goal{'s' if n > 1 else ''} not in the shot data (penalty or own goal)")
    return f"{side['name']} {side['score']}" + (f" ({'; '.join(parts)})" if parts else "")


def match_facts(match, shots, events, team_names, player_names):
    """Every number the LLM may mention, computed in code.

    `match` is a row of matches.parquet, `shots` is core.charts.match_shots output
    (with `xg`), `events` are the events of the same match, the two name arguments
    map team_id / player_id to names. Pass share is the share of passes, which is
    only a proxy for possession (the dataset has no possession field).
    """
    home_id, away_id = int(match["home_team_id"]), int(match["away_team_id"])
    home = {"name": team_names.get(home_id, UNKNOWN), "score": int(match["home_score"])}
    away = {"name": team_names.get(away_id, UNKNOWN), "score": int(match["away_score"])}
    for side, team_id in ((home, home_id), (away, away_id)):
        side.update(_team_stats(team_id, shots, events))
        side["top_shooters"] = _top_shooters(team_id, shots, player_names)
    total_passes = home["passes"] + away["passes"]
    home["pass_share"] = int(round(100 * home["passes"] / total_passes)) if total_passes else 0
    away["pass_share"] = 100 - home["pass_share"] if total_passes else 0

    id_to_side = {home_id: home["name"], away_id: away["name"]}
    chances = shots.sort_values("xg", ascending=False, kind="stable").head(3)  # ties keep minute order
    top_chances = [
        {
            "minute": int(row["minute"]),
            "team": id_to_side[int(row["team_id"])],
            "player": player_names.get(int(row["player_id"]), UNKNOWN),
            "xg": round(float(row["xg"]), 2),
            "goal": bool(row["is_goal"]),
        }
        for _, row in chances.iterrows()
    ]
    # Home minus away, computed here so the model can quote a difference instead of calculating it
    differences = {
        "xg": round(home["xg"] - away["xg"], 2),
        "shots": home["shots"] - away["shots"],
        "on_target": home["on_target"] - away["on_target"],
        "passes": home["passes"] - away["passes"],
        "pass_share": home["pass_share"] - away["pass_share"],
    }
    for side, team_id in ((home, home_id), (away, away_id)):
        side["scorers"] = _scorers(team_id, shots, player_names)
        # goals in the score that are not shots in the data (penalties, own goals)
        side["goals_outside_shots"] = max(0, side["score"] - sum(len(m) for _, m in side["scorers"]))
    return {
        "competition": str(match["competition"]).replace("_", " "),
        "date": str(match["date_utc"]).split(" ")[0],
        "home": home,
        "away": away,
        "differences": differences,
        "top_chances": top_chances,
        # every top chance with the highest xG (after rounding), so a tie is stated by code, not judged by the model
        "best_chances": [c for c in top_chances if c["xg"] == top_chances[0]["xg"]] if top_chances else [],
    }


def facts_to_text(facts):
    """Compact text for the prompt. The grounding check reads numbers from this same text."""
    home, away = facts["home"], facts["away"]
    lines = [
        f"Match: {home['name']} vs {away['name']} ({facts['competition']}, {facts['date']}), "
        f"final score {home['score']}-{away['score']}"
    ]
    for side in (home, away):
        lines.append(
            f"{side['name']}: {side['shots']} shots ({side['on_target']} on target), "
            f"xG {side['xg']:.2f}, {side['passes']} passes ({side['pass_accuracy']}% accurate), "
            f"pass share {side['pass_share']}%"
        )
    d = facts["differences"]
    # every goal named by code, so the model does not count goals from the shooter lines below
    lines.append(f"Goals: {_goals_text(home)}, {_goals_text(away)}")
    lines.append(
        f"Differences ({home['name']} minus {away['name']}): xG {d['xg']:+.2f}, shots {d['shots']:+d}, "
        f"on target {d['on_target']:+d}, passes {d['passes']:+d}, pass share {d['pass_share']:+d} points"
    )
    best = facts["best_chances"]
    if len(best) == 1:
        c = best[0]
        lines.append(f"Best chance by xG: {c['player']} ({c['team']}), minute {c['minute']}, xG {c['xg']:.2f}")
    elif best:
        names = " and ".join(f"{c['player']} ({c['team']}, minute {c['minute']})" for c in best)
        lines.append(f"Best chance by xG: a tie at xG {best[0]['xg']:.2f} between {names}")
    lines.append("Top chances by xG:")
    for c in facts["top_chances"]:
        outcome = "goal" if c["goal"] else "no goal"
        lines.append(f"- minute {c['minute']}, {c['team']}, {c['player']}, xG {c['xg']:.2f}, {outcome}")
    lines.append("Top shooters by xG:")
    for side in (home, away):
        for s in side["top_shooters"]:
            # "total xG" and the best single chance, so the sum is not read as one chance
            if s["shots"] == 1:
                xg = f"1 shot, xG {s['xg']:.2f}"
            else:
                xg = f"{s['shots']} shots, total xG {s['xg']:.2f} (best single chance {s['best']:.2f})"
            lines.append(f"- {side['name']}, {s['player']}: {xg}, goals {s['goals']}")
    lines.append("Note: penalties and own goals are not in the shot and xG data, so shot goals can be below the final score.")
    return "\n".join(lines)
