# AI Match Analyst

[![Tests](https://github.com/dbechrakis/match-analyst/actions/workflows/tests.yml/badge.svg)](https://github.com/dbechrakis/match-analyst/actions/workflows/tests.yml)

**Pick a football match and get a tactical report you can trust.** Code computes every number (shots, xG, passes). A local language model only explains them. A grounding check rejects any claim the numbers do not support, and a named person approves the report before it can be exported.

**[Try the check in your browser](https://dbechrakis.github.io/match-analyst/)**: open one of the 51 reports, change a number or a name, and see whether it is caught.

![Demo: pick Euro 2016 France 2-1 Romania, load the report, the grounding check passes, a reviewer approves, a question is answered live](docs/preview/demo.gif)

## Results

| | First version | Now |
|---|---|---|
| Full reports that pass the grounding check | 0 of 3 | **3 of 3** |
| Answers to questions that pass the check | 8 of 10 | **10 of 10** |
| Euro 2016 reports stored after the check | | **51 of 51** |
| Own xG model, test AUC | 0.763 | **0.779** |

The jump came from reading every rejected draft. Some failures were the model's mistakes, so the code now states goals, best chances and team differences directly. Others were the checker's mistakes, so the checker was fixed. [Full evaluation](evals/EVALUATION.md).

## How it works

![Components and data flow](docs/figures/architecture.png)

- **Code computes, the model explains.** `core/` turns Wyscout match events into a compact facts text with no LLM involved. The model (Qwen3-4B, local, CPU only) writes from that text alone.
- **Every draft is checked.** The check rejects numbers that are not in the facts, numbers given to the wrong team or player, players given to the other team, unknown players and claims the data cannot support. A failed draft gets one rewrite.
- **A person signs off.** Export unlocks only when the check passes and a reviewer enters a name and approves. The file records who approved it and what it was checked against.
- **Private by default.** Nothing leaves the machine unless a cloud model (Groq) is switched on.

## Run it

Needs Docker with about 8 GB of RAM and 6 GB of disk. No GPU.

```sh
mkdir -p models
curl -L --fail -o models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
docker compose -f deploy/compose.prod.yaml up -d --build
```

Open <http://localhost:8080> once all three services are healthy. On Windows, `.\scripts\fetch_model.ps1` downloads and verifies the model. Hash check, troubleshooting and the development setup are in [DETAILS.md](DETAILS.md).

**Stack:** Python · Streamlit · llama.cpp · Docker · nginx · scikit-learn · pytest

## Limits

- The grounding check is built to avoid rejecting correct text, so some errors pass. With the two team names swapped, it catches 49 of the 51 stored reports. It may also miss an error in a sentence that names several players.
- Built on event data, so it cannot speak about possession or off-ball movement, and the check rejects such claims.
- Not for betting or predicting results.

## Context

Course project for ITC 6226 AI Applications Development, The American College of Greece. The graded version is the tag `v1.0-submission`, and everything after it is listed in [DETAILS.md](DETAILS.md#changes-after-submission-v11).

Data: Wyscout match events, Pappalardo et al. (2019), *Scientific Data* 6:236, CC BY 4.0. Model: Qwen3-4B-Instruct-2507, Apache 2.0.

Built by [Dimitris Bechrakis](https://github.com/dbechrakis) · MIT License
