import argparse
import time

import joblib

from app.grounding import check_grounding, roster_surnames
from app.llm_client import LLMError, load_config
from app.report import stream_report
from core.charts import match_shots
from core.data import load_events, load_matches, load_players, load_shots, load_teams
from core.match_stats import facts_to_text, match_facts
from core.xg_model import MODEL_PATH


def main():
    parser = argparse.ArgumentParser(description="Generate an LLM match report and run the grounding check.")
    parser.add_argument("match_id", nargs="?", type=int, help="Wyscout match id (default: first match)")
    parser.add_argument("--question", help="Ask a question instead of writing the full report")
    args = parser.parse_args()

    matches = load_matches()
    row = matches[matches["match_id"] == args.match_id].iloc[0] if args.match_id else matches.iloc[0]
    match_id = int(row["match_id"])
    events = load_events()
    events = events[events["match_id"] == match_id]
    shots = match_shots(load_shots(), match_id, joblib.load(MODEL_PATH))
    players = load_players()
    facts_text = facts_to_text(match_facts(
        row, shots, events,
        load_teams().set_index("team_id")["name"].to_dict(),
        players.set_index("player_id")["short_name"].to_dict(),
    ))

    start = time.perf_counter()
    first = None
    pieces = []
    try:
        for piece in stream_report(load_config(), facts_text, args.question):
            if first is None:
                first = time.perf_counter() - start
            pieces.append(piece)
            print(piece, end="", flush=True)
    except LLMError as err:
        print(f"LLM error: {err}")
        return
    total = time.perf_counter() - start

    result = check_grounding("".join(pieces), facts_text, roster_surnames(players["short_name"]))
    print(f"\n\ntime to first piece: {first:.1f} s | total: {total:.1f} s")
    print("grounding: OK" if result.ok else
          f"grounding: FAILED | numbers not in facts: {result.bad_numbers} | players not in facts: {result.bad_names} | unsupported terms: {result.bad_terms}")


if __name__ == "__main__":
    main()
