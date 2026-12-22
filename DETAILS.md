> The full technical write-up. It was the README until 2026-12-14 and moved here so the README can stay short. Nothing was removed.

# AI Match Analyst

Pick a football match, get a tactical report with charts, ask questions, and approve the report before export.
Code computes every number (shots, xG, passes); a local language model only explains them; a grounding check
flags text that is not supported by the numbers; a named human approves before anything can be exported.

Course project, ITC 6226 AI Applications Development, The American College of Greece (DEREE).
The version submitted for grading is the git tag `v1.0-submission`; see "Changes after submission" below.

![Demo: pick Euro 2016 France 2-1 Romania, load the stored report, grounding check passes, a reviewer approves, a question is answered live by the local model](docs/preview/demo.gif)

| Report with grounding check | Question answered by the local model |
|---|---|
| ![Draft report next to the grounding check](docs/preview/report.png) | ![A live answer that quotes the code-computed xG difference](docs/preview/question.png) |

## How it works

![Components and data flow](docs/figures/architecture.png)

- **Code computes, the model explains.** `core/` (pure Python, no LLM) turns Wyscout events into a compact
  facts text: score, shots, xG from our own logistic regression, passes, top chances, and the differences
  between the teams. The language model (Qwen3-4B, local, CPU only) writes the report from that text only.
- **Every draft is checked.** The grounding check rejects numbers that are not in the facts, numbers or players
  given to the wrong team, players who are not in the facts and terms the data cannot support. A failed
  draft is sent back once with the list of problems.
- **A person signs off.** Export unlocks only when the check passes, a reviewer enters a name and ticks the
  approval box; the exported file records who approved it and the facts it was checked against.

| Result (details in `evals/EVALUATION.md`) | v1.0 (submitted) | v1.1 |
|---|---|---|
| Full reports that pass the grounding check | 0 of 3 | 3 of 3 |
| Answers to questions that pass the grounding check | 8 of 10 | 10 of 10 |
| Euro 2016 reports stored after the check | - | 51 of 51 |
| xG model, test AUC (v1.1 adds whether the shot was a header) | 0.763 | 0.779 |

## What you need

- Docker Desktop (or Docker Engine) with Compose v2.
- About 8 GB of RAM available to Docker (the model container peaks at 3.5 GiB, the app at 0.55 GiB).
- About 6 GB of free disk (2.5 GB model file plus images).
- Internet access for the first build and for the model download.
- CPU only is enough. No GPU is used.

## Run it (production stack)

Run every command from the folder that contains this README.

**1. Download the model (2.5 GB, SHA-256 is verified).**

Windows (PowerShell):

```powershell
.\scripts\fetch_model.ps1
```

Linux or macOS:

```sh
mkdir -p models
curl -L --fail -o models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf" | sha256sum -c -
```

You should see `OK` (Windows) or `...Q4_K_M.gguf: OK` (Linux). If the hash does not match, delete the file and
download again.

**2. Start the stack.**

```powershell
docker compose -f deploy/compose.prod.yaml up -d --build
```

The first run builds the app image and pulls two pinned images. The model container needs up to two minutes to
load the model; the other two services wait for it.

**3. Open the app.**

```powershell
docker compose -f deploy/compose.prod.yaml ps
```

When all three services (`llm`, `app`, `nginx`) show `healthy` or `running`, open <http://localhost:8080>.

**4. Use it.**

1. Choose a competition and a match. Metrics, a shot map and an xG timeline appear.
2. Press **Generate report**. The text streams in (about 45 seconds for a full report on a laptop CPU). If the
   draft fails the grounding check, the model is shown what failed and rewrites it once. A report that passed
   the check is stored, so the next time it loads at once (**Write a new one** asks the model again).
3. Edit the draft if needed. The grounding check re-runs on every change.
4. Enter your name, tick the approval box. **Export approved report** unlocks only when the check passes.
5. Optional: type a question about the match (5 to 300 characters) and press **Ask**.

**5. Stop.**

```powershell
docker compose -f deploy/compose.prod.yaml down
```

## Optional: cloud model (Groq)

By default nothing leaves your machine. To use Groq instead, copy `deploy/.env.example` to `deploy/.env` and set:

```
LLM_PROVIDER=groq
GROQ_API_KEY=<your key>
LLM_MODEL=<a model id available on your Groq account>
```

Then run `up -d --build` again. In this mode the facts text of the selected match and the question you type are
sent to Groq. The local model container still starts but is not used. Never commit or share `deploy/.env`.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "Cannot reach the language model" | The `llm` container is stopped or still loading. Run `docker compose -f deploy/compose.prod.yaml ps`, wait until it is healthy, or start it with `up -d`. |
| `models/...gguf` not found, `llm` exits | Step 1 was skipped or run from another folder. The file must be in `models/` next to `deploy/`. |
| Page loads but stays blank | Reload once. Streamlit loads 100+ small files; the nginx limit allows them, but a very slow start can time out. |
| Port 8080 is in use | Stop the other program, or change `127.0.0.1:8080:8080` in `deploy/compose.prod.yaml`. |
| Docker runs out of memory | Give Docker at least 8 GB (Docker Desktop: Settings, Resources). |

## What is in the packages

| Path | Purpose |
|---|---|
| `deploy/Dockerfile.prod` | App image: pinned base, hash-checked install, non-root, health check. |
| `deploy/compose.prod.yaml` | Three services: `llm`, `app`, `nginx`. Only nginx is published, on 127.0.0.1:8080. |
| `deploy/nginx-default.conf` | Reverse proxy: websocket, rate limits, security headers, long timeout for streaming. |
| `deploy/.env.example` | Provider settings template. |
| `scripts/fetch_model.ps1` | Downloads the model and checks its SHA-256. No model binary is shipped in the zip. |
| `app/`, `core/` | Application code (`core/` has no LLM dependency). |
| `artifacts/`, `data/processed/` | Trained xG model and the processed match data (Parquet). |

`Development.zip` holds `source-code.zip` (the whole repository: `dev/`, `.devcontainer/`, `tests/`, `evals/`,
`scripts/`, `security/` and the application code), loose copies of the development files (`compose.dev.yaml`,
`Dockerfile.dev`, `devcontainer.json`, `requirements.in` and `requirements-dev.in` with their hash-locked `.txt`
files) and `security-scans/` (pip-audit and Trivy results).

## Development (from Development.zip)

Unzip `source-code.zip` and run the commands below from its root folder. All Python runs inside containers; the
host needs only Docker.

```powershell
docker compose -f dev/compose.dev.yaml run --rm dev python -m pytest -q
docker compose -f dev/compose.dev.yaml up -d llm
docker compose -f dev/compose.dev.yaml --profile tools up -d app
```

The last command serves the app on <http://localhost:8501> with the code mounted. In VS Code, "Reopen in
Container" uses `.devcontainer/devcontainer.json`. New packages go into `requirements.in` first and are compiled to
`requirements.txt` with uv inside the pinned `python:3.12-slim`.

## Data, models and licences

- Data: Wyscout soccer match event dataset, Pappalardo et al. (2019), figshare collection 4415000, version 5,
  CC BY 4.0. Please cite: Pappalardo, L. et al. (2019) *A public data set of spatio-temporal match events in soccer
  competitions*, Scientific Data 6:236, <https://doi.org/10.1038/s41597-019-0247-7>, and Pappalardo, L. and Massucco, E.
  (2019) *Soccer match event dataset*, figshare, <https://doi.org/10.6084/m9.figshare.c.4415000.v5>.
- Language model: Qwen3-4B-Instruct-2507 (Qwen Team), Apache 2.0, GGUF Q4_K_M, run with llama.cpp (MIT).
- xG model: our own logistic regression on shot distance, angle and whether the shot was a header (v1.0: distance
  and angle only).
- Source code: MIT licence (`LICENSE`). Data and models keep their own licences above. Not for betting or for
  predicting results.

## Changes after submission (v1.1)

- **The draft EULA is gone.** It was an unfinished template written for the course. The code is under the MIT licence and
  the data and models keep their own (above). The submitted slides and report still mention it.
- **Stricter grounding check** (`app/grounding.py`). Besides numbers that are not in the facts, it now flags
  numbers written as words before a counted noun ("two goals", "scored twice"), and numbers given to the wrong
  team or player: in a clause that names one player (or one team), every number must be on a fact line of that
  player or team. Clauses with no name or several names are not judged, so the check may miss an error but
  should not reject correct text.
- **Signs are checked** (2026-12-22). A written sign that contradicts the facts ("-0.70" for a difference of +0.70) is
  flagged, except in a sentence about the second team, whose side has the other sign. The check used to read
  the number alone. All 51 stored reports still pass. A direction given in words ("fewer shots") is not checked.
- **Teams the wrong way round** (2026-12-22). Swapping the two team names in each of the 51 stored reports showed
  that 10 of the swapped texts still passed. The check now also flags a player given to the other team
  ("Belgium's Z. Ibrahimović") and a pair in brackets given the wrong way round ("Romania had more passes (501 vs
  279)"). It catches 49 of the 51. The other two write the pair without brackets. All 51 stored reports still pass, and
  the new rules flag none of the 38 rejected drafts in `evals/rejected_reports.json`, so no false alarm was found.
- **A demo page** (`demo/`). It shows the stored reports with their shots and lets a visitor plant a mistake and see the
  check react. It has no model and no server: `demo/grounding.js` is a copy of `app/grounding.py`. After a change to the
  check, change both and run `python -m scripts.export_demo`. The tests compare the two copies on the same texts
  (`python -m pytest tests/test_demo.py` and `node --test tests/demo.test.js`). To look at it, open `demo/index.html`.
- **One rewrite on failure** (`app/report.py`). The failed draft and the list of problems go back to the model,
  which writes the answer again; the second text is checked the same way. Re-run the evaluation with
  `python -m evals.run_evals` (writes `evals/results_v1_1.md`; `evals/results.md` is the submitted run).
- **Stored reports** (`app/report_cache.py`). The key is a hash of the model name, prompt and facts, so any
  change produces a new report. `python -m scripts.precompute_reports --competition European_Championship`
  writes reports in advance to `data/report_cache/` (shipped in the image); the production stack also keeps
  new reports in the `report_cache` volume. Stored reports still pass through the grounding check and the
  human approval.
- **CI**: `.github/workflows/tests.yml` runs the test suite in the dev image on every push.
- **xG knows headers** (`core/xg_model.py`). The submitted model used distance and angle only and expected 279
  goals from the 1,401 headers in the test set, where 171 were scored; with a header feature it expects 169.
  `python -m scripts.compare_xg` compares the two on the same split (`artifacts/xg_comparison.json`);
  `python -m scripts.train_xg` trains the app's model. The saved model carries its feature list, so code and
  artifact cannot drift apart.
- **Best chance stated by code**: the facts name the chance with the highest xG, or the tie when two chances
  have the same value, so the model no longer calls one of two equal chances "the highest".
- **Every goal stated by code**: the facts list each goal with scorer and minute, and the goals that are not
  shots in the data (penalties, own goals), so the model no longer counts goals from the top shooters.
- **Shooter lines give total xG and the best single chance** ("4 shots, total xG 0.64 (best single chance
  0.27)"), so the model no longer reads a player's total as one chance.
- **A rewrite keeps the form of the task**: a rejected answer is rewritten as an answer to the same question,
  a rejected report as an analysis.
- **The check accepts a correct "no"**: "possession" is allowed only in a sentence that says the data does not
  show it, and a pair in brackets such as "(501 vs 279)" is no longer given to the team named just before it.
  A count of chances ("two chances") is checked against the facts but not given to a team or player, because
  the facts hold no such count.
- **Page tests** (`tests/test_app.py`): Streamlit's AppTest runs the page headless and checks that export stays
  locked until the check passes, a name is given and the box is ticked, and that an injected question is
  blocked before the model. They run in CI with the other tests.
- **Differences computed in code** (`core/match_stats.py`). The facts include a line such as
  "Differences (France minus Romania): xG +0.55, shots +6, ...", so the model quotes a difference instead of
  subtracting; the rewrite prompt also tells it to write only about the match.
- **Rejected drafts are kept** (`evals/rejected_reports.json`): every draft that failed the check while the
  reports were precomputed, with the problems found. Reading them showed which rejections were the model's
  mistakes and which were the check's, and led to the fixes in Steps 9.7 to 9.14 (see `evals/EVALUATION.md`).
- **Prompt cache limit**: llama.cpp keeps up to 8 GiB of earlier prompts in RAM by default, more than the llm
  container's 6 GiB limit, which slowed generation to 0.2 tokens/s after hours. `--cache-ram 1024` in both
  compose files keeps it below the limit.
- **Preview**: the GIF and screenshots in `docs/preview/` were taken from the running app with a headless browser.
