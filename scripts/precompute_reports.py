"""Write the match reports in advance and store the ones that pass the grounding check.

Run inside the dev container with the llm service up:
    python -m scripts.precompute_reports --competition European_Championship
About 35 seconds per match on a laptop CPU (more when a rewrite is needed). Reports go to data/report_cache/
and are shipped in the production image, so the app shows them without waiting for the model.
Matches that already have a stored report are skipped, so the script can be stopped and run again.
Every draft that failed the grounding check is kept in evals/rejected_reports.json with the problems found,
to tell a model mistake from a check that is too strict.
"""
import argparse
import json
from pathlib import Path

import joblib

from app.grounding import roster_surnames
from app.llm_client import LLMError, load_config
from app.report import build_messages, generate_report
from app.report_cache import SHIPPED_DIR, cache_key, load_cached, save_cached
from core.charts import match_shots
from core.data import load_events, load_matches, load_players, load_shots, load_teams
from core.match_stats import facts_to_text, match_facts
from core.xg_model import MODEL_PATH

REJECTED = Path("evals/rejected_reports.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--competition", default="European_Championship")
    parser.add_argument("--limit", type=int, default=None, help="stop after this many matches")
    args = parser.parse_args()

    config = load_config()
    players = load_players()
    roster = roster_surnames(players["short_name"])
    player_names = players.set_index("player_id")["short_name"].to_dict()
    teams = load_teams().set_index("team_id")["name"].to_dict()
    matches = load_matches()
    events, shots, model = load_events(), load_shots(), joblib.load(MODEL_PATH)

    pool = matches[matches["competition"] == args.competition].sort_values("date_utc")
    if args.limit:
        pool = pool.head(args.limit)
    rejected = json.loads(REJECTED.read_text(encoding="utf-8")) if REJECTED.is_file() else {}
    stored = skipped = failed = 0
    for i, row in enumerate(pool.itertuples(index=False), start=1):
        row = row._asdict()
        match_id = int(row["match_id"])
        facts = match_facts(row, match_shots(shots, match_id, model), events[events["match_id"] == match_id],
                            teams, player_names)
        facts_text = facts_to_text(facts)
        key = cache_key(config.model, build_messages(facts_text))
        if load_cached(key, [SHIPPED_DIR]):
            skipped += 1
            continue
        try:
            report = generate_report(config, facts_text, roster, team_names=(facts["home"]["name"],
                                                                               facts["away"]["name"]))
        except LLMError as err:
            print(f"stopped: {err}")
            break
        if report.rejected:
            rejected[str(match_id)] = {"match": row["label"], "stored": report.grounding.ok,
                                       "facts": facts_text, "drafts": report.rejected}
            REJECTED.write_text(json.dumps(rejected, ensure_ascii=False, indent=2), encoding="utf-8")
        if report.grounding.ok:
            save_cached(key, report.text, config.model, SHIPPED_DIR)
            stored += 1
            status = "stored" if report.attempts == 1 else "stored after rewrite"
        else:
            failed += 1
            status = "not stored: " + "; ".join(report.grounding.problems())
        print(f"[{i}/{len(pool)}] {row['label']}: {status}", flush=True)
    print(f"stored {stored}, already stored {skipped}, failed the check {failed}")


if __name__ == "__main__":
    main()
