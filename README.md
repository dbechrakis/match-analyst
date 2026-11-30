# AI Match Analyst

Pick a football match, get a tactical report with charts, ask questions, and approve the report before export.
Code computes every number (shots, xG, passes); a local language model only explains them; a grounding check
flags text that is not supported by the numbers; a named human approves before anything can be exported.

Course project, ITC 6226 AI Applications Development, The American College of Greece (DEREE).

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
2. Press **Generate report**. The text streams in (about 45 seconds for a full report on a laptop CPU).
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
| `EULA.md` | Draft end user licence agreement for legal review. |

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
- xG model: our own logistic regression on shot distance and angle.
- Not for betting or for predicting results. See `EULA.md`.
