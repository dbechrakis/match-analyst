import json
from pathlib import Path

from app.grounding import check_grounding
from scripts.export_demo import build, to_js

DEMO = Path("demo/data.js").read_text(encoding="utf-8")


def test_the_page_data_matches_what_the_app_computes():
    assert to_js(build()) == DEMO


def test_the_shared_cases_still_hold_for_the_python_check():
    # demo/grounding.js is a copy of app/grounding.py. After a change here, change it there too
    # and run scripts/export_demo.py; tests/demo.test.js compares the two.
    data = json.loads(DEMO.split("window.DEMO = ")[1].rstrip(";\n"))
    matches = {m["id"]: m for m in data["matches"]}
    cases = json.loads(Path("tests/demo_cases.json").read_text(encoding="utf-8"))
    assert {c["match"] for c in cases} == set(matches)
    for case in cases:
        m = matches[case["match"]]
        result = check_grounding(case["text"], m["facts"], set(data["roster"]), (m["home"]["name"], m["away"]["name"]))
        assert result.problems() == case["problems"], case["text"]
