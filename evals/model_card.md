# Qwen3-4B-Instruct-2507: model card summary

Sources: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 and https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF (read 2026-11-22).

## Identity and license
- Base model: Qwen/Qwen3-4B-Instruct-2507, Qwen Team. License: Apache 2.0.
- File used: unsloth GGUF, quantisation Q4_K_M (listed size 2.5 GB), license Apache 2.0.
- Pinned SHA-256 of our file: `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` (checked by scripts/fetch_model.ps1).
- Citation: Qwen Team (2025), *Qwen3 Technical Report*, arXiv:2505.09388.

## Architecture
- Causal language model, 4.0B parameters (3.6B non-embedding), 36 layers.
- Grouped-query attention: 32 query heads, 8 key/value heads.
- Native context 262,144 tokens. We run 8,192 (llama.cpp `--ctx-size 8192`) to fit CPU RAM.
- Non-thinking model only: no `<think>` blocks in the output.

## Recommended settings vs ours
- Card: temperature 0.7, top_p 0.8, top_k 20, min_p 0, output up to 16,384 tokens.
- Ours: temperature 0.2 in the app and 0 in the evals, max 400 tokens. Reason: we want short, factual,
  repeatable text that quotes numbers, not creative writing.

## Benchmarks reported on the card (Qwen3-4B-Instruct-2507, with Qwen3-4B Non-Thinking in brackets)
| Area | Benchmark | Score |
|---|---|---|
| Knowledge | MMLU-Pro | 69.6 (58.0) |
| Knowledge | MMLU-Redux | 84.2 (77.3) |
| Knowledge | GPQA | 62.0 (41.7) |
| Reasoning | ZebraLogic | 80.2 (35.2) |
| Reasoning | LiveBench 20241125 | 63.0 (48.4) |
| Alignment | IFEval (instruction following) | 83.4 (81.2) |
| Alignment | Arena-Hard v2 (win rate judged by GPT-4.1) | 43.4 (9.5) |
| Alignment | WritingBench | 83.4 (68.5) |
| Agent | BFCL-v3 (function calling) | 61.9 (57.6) |
| Multilingual | MultiIF | 69.0 (61.3) |
| Multilingual | INCLUDE | 60.1 (53.8) |

Most relevant to this app: IFEval (it must follow "quote only these numbers, never calculate") and
WritingBench (it writes a short report). These are vendor-reported numbers, not our measurements;
our own cases are in EVALUATION.md.
