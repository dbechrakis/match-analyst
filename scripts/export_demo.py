"""Write what the static demo page needs: demo/data.js and the shared test cases of the grounding check.

    python -m scripts.export_demo

The page has no server and no model. It shows the stored Euro 2016 reports, and runs a JavaScript copy of
app/grounding.py (demo/grounding.js) in the browser. tests/demo_cases.json holds texts with the result of the
Python check: tests/test_demo.py checks it against Python and tests/demo.test.js against JavaScript, so the two
copies cannot drift apart.
"""
import json
import random
import re
from pathlib import Path

import joblib

from app.grounding import check_grounding, roster_surnames
from app.report import build_messages
from app.report_cache import SHIPPED_DIR, cache_key, load_cached
from core.charts import _to_metres, match_shots
from core.data import load_events, load_matches, load_players, load_shots, load_teams
from core.match_stats import facts_to_text, match_facts
from core.xg_model import MODEL_PATH

COMPETITION = "European_Championship"
MODEL_NAME = "qwen3-4b-instruct-2507"
DATA = Path("demo/data.js")
CASES = Path("tests/demo_cases.json")
SIDE = ("name", "score", "shots", "on_target", "xg", "passes", "pass_accuracy", "pass_share")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _shots(df, home_id, names):
    """[side, minute, x, y, xG, goal, player] in metres; the away team is mirrored to attack left."""
    out = []
    for mirror in (False, True):
        team = df[(df["team_id"] != home_id) == mirror]
        x, y = _to_metres(team, mirror)
        for i, row in enumerate(team.itertuples()):
            out.append([int(mirror), round(float(row.minute), 2), round(float(x[i]), 1), round(float(y[i]), 1),
                        round(float(row.xg), 3), int(row.is_goal), names.get(row.player_id, "Unknown")])
    return sorted(out, key=lambda s: s[1])


def build():
    players = load_players()
    names = players.set_index("player_id")["short_name"].to_dict()
    teams = load_teams().set_index("team_id")["name"].to_dict()
    matches, events = load_matches(), load_events()
    shots, model = load_shots(), joblib.load(MODEL_PATH)
    pool = matches[matches["competition"] == COMPETITION].sort_values(["date_utc", "match_id"])
    events = events[events["match_id"].isin(pool["match_id"])]
    out = []
    for _, row in pool.iterrows():
        match_id = int(row["match_id"])
        df = match_shots(shots, match_id, model)
        facts = match_facts(row, df, events[events["match_id"] == match_id], teams, names)
        text = facts_to_text(facts)
        report = load_cached(cache_key(MODEL_NAME, build_messages(text)), [SHIPPED_DIR])
        if report is None:
            raise SystemExit(f"no stored report for {row['label']}")
        out.append({
            "id": match_id, "date": facts["date"], "home": {k: facts["home"][k] for k in SIDE},
            "away": {k: facts["away"][k] for k in SIDE}, "facts": text, "report": report["text"],
            "shots": _shots(df, int(row["home_team_id"]), names),
        })
    return {"model": MODEL_NAME, "roster": sorted(roster_surnames(players["short_name"])), "matches": out}


def to_js(data):
    return "// Written by scripts/export_demo.py. Do not edit.\nwindow.DEMO = " + json.dumps(
        data, ensure_ascii=False, separators=(",", ":")) + ";\n"


def _changed(text, match, roster, rng):
    """One random edit of a report: the kinds of mistake a model makes, and harmless ones."""
    home, away = match["home"]["name"], match["away"]["name"]
    numbers = list(NUMBER.finditer(text))
    kind = rng.randrange(11)
    if kind == 0:  # another number, often one that exists elsewhere in the facts
        hit, new = rng.choice(numbers), rng.choice(NUMBER.findall(match["facts"]) + [str(rng.randrange(100))])
        return text[:hit.start()] + new + text[hit.end():]
    if kind == 1:
        return text.replace(home, "\0").replace(away, home).replace("\0", away)
    if kind == 2:
        return text + f" {rng.choice(roster)} was the best player."
    if kind == 3:
        return text + rng.choice([f" {home} had more possession.", " The data does not show possession."])
    if kind == 4:  # one decimal less
        hit = rng.choice(numbers)
        return text[:hit.start()] + (hit.group()[:-1] if "." in hit.group() else hit.group()) + text[hit.end():]
    if kind == 5:
        word = rng.choice(["two", "Three", "five", "twelve", "twice", "one"])
        return text + f" {rng.choice([home, away])} had {word} {rng.choice(['shots', 'clear chances', 'teams'])}."
    if kind == 6:
        return text + f" The xG difference was {rng.choice('+-−')}{rng.choice(NUMBER.findall(match['facts']))}."
    if kind == 7:
        a, b = rng.sample(NUMBER.findall(match["facts"]), 2)
        return text + f" {home} outshot {away}, {a} to {b} ({b} vs {a})."
    if kind == 8:
        words = re.findall(r"[A-Z]\. [^\W\d_]+", match["facts"]) or ["M. Neuer"]
        return text + rng.choice([" {}'s {} was sharp.", " {1} ({0}) was sharp."]).format(rng.choice([home, away]), rng.choice(words))
    if kind == 9:
        a, b = rng.sample(NUMBER.findall(match["facts"]), 2)
        return text + f" {rng.choice([home, away])} had {rng.choice(['more', 'fewer', 'many'])} passes ({a} vs {b})."
    words = text.split(" ")
    del words[rng.randrange(len(words))]
    return " ".join(words)


def cases(data, per_match=4, seed=0):
    rng, roster = random.Random(seed), set(data["roster"])
    out = []
    for match in data["matches"]:
        names = (match["home"]["name"], match["away"]["name"])
        texts = [match["report"]]
        while len(texts) < per_match + 1:
            text = _changed(rng.choice(texts), match, data["roster"], rng)
            if text not in texts:
                texts.append(text)
        for text in texts:
            result = check_grounding(text, match["facts"], roster, names)
            out.append({"match": match["id"], "text": text, "problems": result.problems()})
    return out


def main():
    data = build()
    DATA.write_text(to_js(data), encoding="utf-8")
    CASES.write_text(json.dumps(cases(data), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(data['matches'])} matches, {DATA.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
