# AI Match Analyst

[![Tests](https://github.com/dbechrakis/match-analyst/actions/workflows/tests.yml/badge.svg)](https://github.com/dbechrakis/match-analyst/actions/workflows/tests.yml)

**Can you trust a football report written by AI?** Here code computes every number, a local language model only explains them, and a check rejects any claim the numbers do not support. A named person approves the report before it can be exported.

**[Try the check in your browser](https://dbechrakis.github.io/match-analyst/)**: open one of the 51 reports, change a number or a name, and see whether it is caught.

[![Demo: pick Euro 2016 France 2-1 Romania, load the report, the grounding check passes, a reviewer approves, a question is answered live](docs/preview/demo.gif)](https://dbechrakis.github.io/match-analyst/)

## Results

| | First version | Now |
|---|---|---|
| Full reports that pass the grounding check | 0 of 3 | **3 of 3** |
| Answers to questions that pass the check | 8 of 10 | **10 of 10** |
| Euro 2016 reports that pass the check | | **51 of 51** |

The jump came from reading every rejected draft. Some mistakes were the model's and some were the checker's, and both were fixed. [Full evaluation](evals/EVALUATION.md).

## How it works

```mermaid
flowchart LR
    A[Match events] --> B[Code computes<br/>the facts]
    B --> C[Local model<br/>writes the report]
    C --> D{Check}
    D -- fails --> C
    D -- passes --> E[A person approves]
    E --> F[Export]
```

[The full diagram](docs/figures/architecture.png)

- **Code computes, the model explains.** It writes only from a short list of facts that the code made.
- **Every draft is checked** for invented numbers, unknown players, and numbers or players given to the wrong team. A failed draft gets one rewrite.
- **A person signs off.** The exported file records who approved it.
- **Private by default.** The model runs on your own machine, without a GPU.

## Run it

Needs Docker, about 8 GB of RAM and 6 GB of disk.

```sh
mkdir -p models
curl -L --fail -o models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
docker compose -f deploy/compose.prod.yaml up -d --build
```

Open <http://localhost:8080> once all three services are healthy. Windows, troubleshooting and development are in [DETAILS.md](DETAILS.md).

## Limits

- **Some errors pass,** because the check avoids rejecting correct text. With the two team names swapped, it catches 49 of 51 reports.
- **It sees only events on the ball,** so it cannot speak about possession or movement.
- **It does not predict results.**

Course project for ITC 6226 AI Applications Development, The American College of Greece. The graded version is the tag `v1.0-submission`. [What changed since](DETAILS.md#changes-after-submission-v11).

Data: Wyscout match events, Pappalardo et al. (2019), *Scientific Data* 6:236, CC BY 4.0. Model: Qwen3-4B-Instruct-2507, Apache 2.0.

Built by [Dimitris Bechrakis](https://github.com/dbechrakis) · MIT License
