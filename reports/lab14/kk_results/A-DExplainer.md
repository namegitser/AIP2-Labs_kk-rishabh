# Lab 14 Parts A–D — what each part asked and where KK's answer is

| Part | Question | Status | Evidence |
|---|---|---|---|
| A1 Speed | decode/prefill/TTFT/resident for each model, 5 runs | Done (4 models) | `speed_*.json`, `speed_wsl_granite4.json` |
| A2 Arithmetic | weights + KV estimate vs resident; explain misses >10% | Done | `arithmetic_check.md` |
| A3 Context | resident memory at two contexts; default context | Done (4K vs 32K) | `context_*.json`, `context_study.md` |
| B1 Quality | harness, API baseline alongside, en and hi-en split | Done: granite4 n=40, Qwen n=10, API n=120 | `quality_*.json` |
| B2 Thinking failure | run without `--no-think`, what the harness shows | Done on 1 ticket (agreed) | `thinking_failure.json` |
| C Quantisation | same model, Q4 vs Q8: speed, memory, quality; noise | Done; quality within noise | 2B Q4/Q8 speed + quality files |
| D1 Portability | same harness via LM Studio / llama-server | **Not done** — honest negative result | — |
| D2 Recommendation | laptop + server, deciding number, change-of-mind condition | Done | `report.md` |

Limits: Qwen quality runs used 10 tickets with 1 Hinglish ticket each, so no
language-specific conclusion is drawn from them. No numbers were estimated in
place of a missing run.
