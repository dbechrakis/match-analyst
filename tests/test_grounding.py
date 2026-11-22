import json

import httpx

from app.grounding import check_grounding, roster_surnames, surname
from app.llm_client import LLMConfig
from app.report import build_messages, generate_report

FACTS = (
    "Match: France vs Romania (European Championship, 2016-06-10), final score 2-1\n"
    "France: 14 shots (6 on target), xG 1.53, 501 passes (84% accurate), pass share 64%\n"
    "- minute 56, France, O. Giroud, xG 0.30, goal"
)
ROSTER = roster_surnames(["O. Giroud", "A. Griezmann", "B. Stancu", "Pe"])


def test_numbers_from_facts_pass():
    text = "France won 2-1 with 14 shots, 6 on target and 1.53 xG. Giroud scored in minute 56 (xG 0.30)."
    assert check_grounding(text, FACTS, ROSTER).ok


def test_invented_number_is_flagged():
    result = check_grounding("France had 17 shots and 2.40 xG.", FACTS, ROSTER)
    assert result.bad_numbers == ["17", "2.40"] and not result.ok


def test_rounding_of_a_decimal_is_allowed_but_a_whole_number_is_not():
    assert check_grounding("About 1.5 xG.", FACTS).ok
    assert check_grounding("About 0.3 xG.", FACTS).ok
    assert check_grounding("About 500 passes.", FACTS).bad_numbers == ["500"]


def test_derived_numbers_are_flagged():
    # 14 - 8 would be a calculation by the model; 8 is not in these facts
    assert check_grounding("France took 8 more shots.", FACTS).bad_numbers == ["8"]


def test_player_not_in_facts_is_flagged_but_player_in_facts_is_not():
    result = check_grounding("Giroud and Griezmann combined well.", FACTS, ROSTER)
    assert result.bad_names == ["Griezmann"]


def test_possession_is_flagged_because_the_data_only_has_pass_share():
    result = check_grounding("France dominated Possession with 64%.", FACTS)
    assert result.bad_terms == ["possession"] and not result.ok
    assert check_grounding("France had a pass share of 64%.", FACTS).ok


def test_short_surnames_are_ignored_and_surname_helper_works():
    assert "Pe" not in ROSTER
    assert surname("O. Giroud") == "Giroud" and surname("") == ""


def test_build_messages_for_report_and_question():
    report = build_messages(FACTS)
    assert report[0]["role"] == "system" and FACTS in report[1]["content"]
    question = build_messages(FACTS, "Who had the best chance?")
    assert "Who had the best chance?" in question[1]["content"]


def _llm_says(text):
    chunk = json.dumps({"choices": [{"delta": {"content": text}}]})
    body = f"data: {chunk}\n\ndata: [DONE]\n\n".encode()
    return httpx.MockTransport(lambda request: httpx.Response(200, content=body))


def test_generate_report_runs_grounding_on_the_answer():
    config = LLMConfig("local", "http://llm:8081/v1", "m", "")
    good = generate_report(config, FACTS, ROSTER, transport=_llm_says("France had 14 shots."))
    assert good.text == "France had 14 shots." and good.grounding.ok
    bad = generate_report(config, FACTS, ROSTER, transport=_llm_says("France had 99 shots."))
    assert bad.grounding.bad_numbers == ["99"]
