# Candidate LLM cases (observed during Step 3, for Step 5)

Match: France 2-1 Romania (Euro 2016, match 1694390). Model: Qwen3-4B-Instruct-2507 Q4_K_M, local llama.cpp.
Timings are from the first real runs on the CPU-only laptop.

## Successful
- Full report, grounding OK. Numbers (501 vs 279 passes, xG 1.53 vs 0.83, shooters) all quoted from the facts.
  time to first piece 13.6 s (cold prompt), total 45.2 s.
- Question "Who had the best chance of the match?" answered from the facts, grounding OK. First piece 1.1 s (prompt cached), total 11.3 s.

## Unsuccessful (grounding check does NOT catch these)
- Report says "possession" ("France dominated possession") although the system prompt forbids it:
  the data only has pass share. Every number is grounded, the claim is not.
- Best-chance question: top two chances are both shown as xG 0.30 (Stancu minute 3, Giroud minute 56).
  The model answered Giroud and called it "the highest xG value". Numbers grounded, conclusion unsupported.
- Report ignores the second French goal and does not mention Romania's penalty (not in the shot data by design).

## Caught by the grounding check (after the possession rule was added)
- Second run of the full report: all numbers and players grounded, but the last sentence again says
  "possession". Result: grounding FAILED, unsupported terms ['possession']. This is the check working as intended.
  time to first piece 2.0 s, total 31.2 s.
