"""Write evals/profile_request.json: the France-Romania report request, used by scripts/profile_prod.ps1.

The facts text is taken from evals/results.json (written by evals/run_evals.py), so the prompt is the
same one the app sends. The file is plain ASCII so PowerShell can pipe it safely.
"""
import json
from pathlib import Path

from app.report import build_messages

RESULTS = Path("evals/results.json")
OUT = Path("evals/profile_request.json")


def main():
    results = json.loads(RESULTS.read_text(encoding="utf-8"))["results"]
    facts_text = next(r["facts"] for r in results if r["id"] == "report_fra_rou")
    body = {
        "model": "qwen3-4b-instruct-2507",
        "messages": build_messages(facts_text),
        "max_tokens": 400,
        "temperature": 0,
        "stream": False,
        "cache_prompt": False,
    }
    OUT.write_text(json.dumps(body), encoding="ascii")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
