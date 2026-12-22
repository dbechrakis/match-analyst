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


def test_a_sign_that_contradicts_the_facts_is_flagged():
    facts = (
        "France: 14 shots, xG 1.53\nRomania: 8 shots, xG 0.83\n"
        "Differences (France minus Romania): xG +0.70, shots +6, on target -2"
    )
    assert check_grounding("The xG difference was -0.70.", facts).bad_numbers == ["-0.70"]
    assert check_grounding("The xG difference was \u22120.70.", facts).bad_numbers == ["-0.70"]
    assert check_grounding("France were +2 on target.", facts).bad_numbers == ["+2"]
    assert check_grounding("France had -14 shots.", facts).bad_numbers == ["-14"]
    # the same difference, seen from the second team
    assert check_grounding("Romania had an xG difference of -0.70.", facts).ok
    for text in ("The xG difference was +0.70.", "France led by 0.70 xG.", "Shots were 14 - 8.", "- 14 shots\n-6 on target"):
        assert check_grounding(text, facts).ok, text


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


FACTS_TWO_TEAMS = (
    "Match: France vs Romania (European Championship, 2016-06-10), final score 2-1\n"
    "France: 14 shots (6 on target), xG 1.53, 501 passes (84% accurate), pass share 64%\n"
    "Romania: 9 shots (3 on target), xG 0.83, 279 passes (77% accurate), pass share 36%\n"
    "Top chances by xG:\n"
    "- minute 3, Romania, B. Stancu, xG 0.30, no goal\n"
    "- minute 56, France, O. Giroud, xG 0.30, goal\n"
    "Top shooters by xG:\n"
    "- France, O. Giroud: 4 shots, xG 0.83, goals 1\n"
    "- Romania, B. Stancu: 2 shots, xG 0.42, goals 0"
)
TEAMS = ("France", "Romania")


def test_possession_is_allowed_only_where_the_answer_says_the_data_does_not_show_it():
    answer = ("France had more passes than Romania (501 vs 279). France's pass share was 64% compared to "
              "Romania's 36%. The data does not show which team had more possession.")
    assert check_grounding(answer, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok
    assert check_grounding("The facts don't show possession; France had a 64% pass share.",
                           FACTS_TWO_TEAMS, ROSTER, TEAMS).ok
    mixed = "France dominated possession. The data does not show possession."
    assert check_grounding(mixed, FACTS_TWO_TEAMS, ROSTER, TEAMS).bad_terms == ["possession"]


def test_a_pair_in_brackets_is_not_given_to_the_team_before_it():
    text = "France had more passes than Romania (501 vs 279)."
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok
    # the numbers are still checked against the facts
    assert check_grounding("More passes than Romania (501 vs 999).", FACTS_TWO_TEAMS, ROSTER, TEAMS).bad_numbers == ["999"]


def test_a_count_of_chances_is_checked_against_the_facts_but_not_attributed():
    # Giroud's fact lines have no 2, but the facts hold no count of chances to check it against
    text = "Giroud had two chances rated at xG 0.30. Romania created one high-quality chance."
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok
    assert check_grounding("Giroud had 99 chances.", FACTS_TWO_TEAMS, ROSTER, TEAMS).bad_numbers == ["99"]
    # other counted nouns are still attributed: Giroud has 4 shots, not 2
    assert not check_grounding("Giroud had two shots.", FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_trailed_separates_the_two_sides():
    text = "Romania's xG of 0.83 trailed France's 1.53."
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok
    assert not check_grounding("Romania's xG of 1.53 trailed France's 0.83.", FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_numbers_swapped_between_teams_are_flagged():
    result = check_grounding("France had 9 shots and Romania had 14.", FACTS_TWO_TEAMS, ROSTER, TEAMS)
    assert result.bad_numbers == []  # both numbers exist somewhere in the facts
    assert result.bad_attributions == ["9 (France)", "14 (Romania)"] and not result.ok


def test_correctly_attributed_text_passes():
    text = (
        "France had 14 shots and 501 passes, compared to Romania's 9 shots. "
        "O. Giroud scored in minute 56 with 4 shots. Stancu had the first chance (minute 3)."
    )
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_number_given_to_the_wrong_player_is_flagged():
    result = check_grounding("Stancu took 4 shots.", FACTS_TWO_TEAMS, ROSTER, TEAMS)
    assert result.bad_attributions == ["4 (Stancu)"]


def test_clause_with_two_names_is_not_judged():
    # 4 is Giroud's, not Stancu's; with two players named, the clause is skipped rather than guessed
    assert check_grounding("Giroud outshone Stancu with 4 shots.", FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_number_words_are_checked():
    assert check_grounding("France had seventeen shots.", FACTS_TWO_TEAMS).bad_numbers == ["seventeen"]
    result = check_grounding("Giroud scored twice.", FACTS_TWO_TEAMS, ROSTER, TEAMS)
    assert result.bad_attributions == ["twice (Giroud)"]
    assert check_grounding("Giroud scored one goal.", FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_number_words_in_ordinary_prose_are_ignored():
    text = "No one doubted the two teams. One of the chances was a goal for France."
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_problems_lists_every_kind_of_failure():
    result = check_grounding("France had 9 shots and 99 passes, Possession too.", FACTS_TWO_TEAMS, ROSTER, TEAMS)
    problems = result.problems()
    assert problems[0] == "numbers not in the facts: 99"
    assert "terms the data cannot support: possession" in problems
    assert "numbers given to the wrong team or player: 9 (France)" in problems


def _llm_says_in_turn(*texts):
    bodies = iter(texts)
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        chunk = json.dumps({"choices": [{"delta": {"content": next(bodies)}}]})
        return httpx.Response(200, content=f"data: {chunk}\n\ndata: [DONE]\n\n".encode())

    return httpx.MockTransport(handler), seen


def test_failed_answer_is_rewritten_once_with_the_check_result():
    config = LLMConfig("local", "http://llm:8081/v1", "m", "")
    transport, seen = _llm_says_in_turn("France dominated possession.", "France had a 64% pass share.")
    report = generate_report(config, FACTS_TWO_TEAMS, ROSTER, transport=transport, team_names=TEAMS)
    assert report.grounding.ok and report.attempts == 2
    assert report.text == "France had a 64% pass share."
    retry = seen[1]["messages"]
    assert retry[-2] == {"role": "assistant", "content": "France dominated possession."}
    assert "possession" in retry[-1]["content"] and "fact check rejected" in retry[-1]["content"]
    assert "short analysis in sentences" in retry[-1]["content"]


def test_rewrite_of_an_answer_repeats_the_question_instead_of_asking_for_a_report():
    config = LLMConfig("local", "http://llm:8081/v1", "m", "")
    transport, seen = _llm_says_in_turn("France had more possession.", "France had a 64% pass share.")
    question = "Which team had more possession?"
    generate_report(config, FACTS_TWO_TEAMS, ROSTER, question=question, transport=transport, team_names=TEAMS)
    feedback = seen[1]["messages"][-1]["content"]
    assert f"Answer only the question that was asked, in one to three sentences: {question}" in feedback
    assert "short analysis" not in feedback


def test_rewrite_stops_after_the_retry_limit():
    config = LLMConfig("local", "http://llm:8081/v1", "m", "")
    transport, seen = _llm_says_in_turn("France had 99 shots.", "France had 98 shots.")
    report = generate_report(config, FACTS_TWO_TEAMS, ROSTER, transport=transport, team_names=TEAMS)
    assert not report.grounding.ok and report.attempts == 2 and len(seen) == 2
    assert report.grounding.bad_numbers == ["98"]


def test_common_word_surname_at_sentence_start_is_a_word():
    roster = ROSTER | {"Given"}
    text = "Given that France scored 2 goals, France deserved it."
    assert check_grounding(text, FACTS_TWO_TEAMS, roster, TEAMS).ok
    assert check_grounding("France beat a team where Given saved.", FACTS_TWO_TEAMS, roster).bad_names == ["Given"]


def test_each_line_is_its_own_clause():
    text = "France: 14 shots, pass share 64%\nRomania: 9 shots, pass share 36%"
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_word_of_a_team_name_is_not_a_player():
    facts = (
        "Match: Poland vs Northern Ireland (European Championship, 2016-06-12), final score 1-0\n"
        "Poland: 18 shots (5 on target), xG 1.07, 551 passes (86% accurate), pass share 72%\n"
        "Northern Ireland: 2 shots (0 on target), xG 0.08, 216 passes (64% accurate), pass share 28%"
    )
    roster = {"Ireland", "Milik"}  # a player called Ireland exists in the dataset
    text = "Poland outplayed Northern Ireland with 1.07 xG."  # flagged as '1.07 (Ireland)' before the fix
    assert check_grounding(text, facts, roster, ("Poland", "Northern Ireland")).ok


def test_rejected_drafts_are_kept_with_their_problems():
    config = LLMConfig("local", "http://llm:8081/v1", "m", "")
    transport, _ = _llm_says_in_turn("France had 99 shots.", "France had 14 shots.")
    report = generate_report(config, FACTS_TWO_TEAMS, ROSTER, transport=transport, team_names=TEAMS)
    assert report.grounding.ok
    assert report.rejected == [{"text": "France had 99 shots.", "problems": ["numbers not in the facts: 99"]}]
    transport, _ = _llm_says_in_turn("France had 99 shots.", "France had 98 shots.")
    failed = generate_report(config, FACTS_TWO_TEAMS, ROSTER, transport=transport, team_names=TEAMS)
    assert [d["text"] for d in failed.rejected] == ["France had 99 shots.", "France had 98 shots."]


def test_than_separates_the_two_sides_of_a_comparison():
    # "Their" is France; before the fix 64 was given to Romania, the only team named in the clause
    text = "Their pass share (64%) was greater than Romania's (36%)."
    assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok


def test_ranges_comparative_verbs_and_respectively_are_not_misattributed():
    # all three came from rejected drafts of real reports (evals/rejected_reports.json)
    for text in (
        "France controlled the game with more shots (14 to 9) and 501 passes.",
        "Their xG of 1.53 outpaced Romania's 0.83.",
        "Giroud and Stancu had 4 and 2 shots respectively.",
    ):
        assert check_grounding(text, FACTS_TWO_TEAMS, ROSTER, TEAMS).ok, text
    # a single side with a wrong number is still caught
    assert check_grounding("Romania had 14 shots.", FACTS_TWO_TEAMS, ROSTER, TEAMS).bad_attributions == ["14 (Romania)"]


TWO_TEAMS = (
    "Match: Sweden vs Belgium (European Championship, 2016-06-22), final score 0-1\n"
    "Sweden: 9 shots (3 on target), xG 0.84, 364 passes (82% accurate), pass share 50%\n"
    "Belgium: 20 shots (8 on target), xG 1.37, 365 passes (79% accurate), pass share 50%\n"
    "- Sweden, Z. Ibrahimović: 5 shots, total xG 0.35 (best single chance 0.12), goals 0\n"
    "- Belgium, R. Lukaku: 4 shots, total xG 0.49 (best single chance 0.22), goals 0"
)


def check_two_teams(text):
    return check_grounding(text, TWO_TEAMS, roster_surnames(["Z. Ibrahimović", "R. Lukaku"]), ("Sweden", "Belgium"))


def test_a_player_given_to_the_other_team_is_flagged():
    assert check_two_teams("Belgium’s Z. Ibrahimović had 0.35 xG.").bad_teams == ["Ibrahimović (Belgium)"]
    result = check_two_teams("The best was Romelu Lukaku (Sweden).")
    assert not result.ok and result.problems() == ["players given to the wrong team: Lukaku (Sweden)"]
    for text in ("Sweden's Zlatan Ibrahimović had 0.35 xG.", "Lukaku (Belgium) led.", "Belgium's answer to Ibrahimović failed.",
                 "Sweden's plan stopped Lukaku.", "Sweden’s best Lukaku moment came late."):
        assert check_two_teams(text).ok, text


def test_a_pair_in_brackets_the_wrong_way_round_is_flagged():
    assert check_two_teams("Sweden had more shots (20 vs 9).").bad_attributions == ["20 (Sweden)"]
    assert check_two_teams("Belgium had less accurate passing (82% to 79%).").bad_attributions == ["82 (Belgium)"]
    for text in ("Belgium had more shots (20 vs 9).", "Belgium had more shots than Sweden (20 vs 9).",
                 "Shots favoured Belgium (9 vs 20).", "Sweden had fewer shots (9 vs 20)."):
        assert check_two_teams(text).ok, text
