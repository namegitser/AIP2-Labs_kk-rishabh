# Lab 17 Part C — Finance Pack Benchmark Numbers

**Pack:** `finance` (10 dev tasks × 5 runs = 50 runs per configuration, `--approve auto`)

## Summary Comparison

| Metric | Hand-Made Loop (Local) | Hand-Made Loop (API) | OpenAI Agents SDK (API) |
|---|---|---|---|
| **Agent** | `labs/lab17/agent_loop.py` | `labs/lab17/agent_loop.py` | `labs/lab17/sdk_agent.py` |
| **Model** | `ollama_chat/granite4:latest` | `gemini/gemini-3.5-flash-lite` | `gemini/gemini-3.5-flash-lite` |
| **Log File** | [loop_local.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/loop_local.txt) | [loop_api.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/loop_api.txt) | [sdk.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/sdk.txt) |
| **Mean Success (sd)** | **0.240** (0.114) | **0.760** (0.152) | **0.820** (0.045) |
| **Run Range** | 0.10 – 0.40 | 0.60 – 0.90 | 0.80 – 0.90 |
| **`pass@5`** (≥1/5) | 0.500 (5/10) | 1.000 (10/10) | 0.900 (9/10) |
| **`pass^5`** (5/5) | 0.100 (1/10) | 0.200 (2/10) | 0.700 (7/10) |
| **Avg Cost / Task** | \$0.00000 | \$0.00304 | \$0.00359 |
| **Avg Tokens / Task** | 9,112 in + 241 out | 6,264 in + 270 out | 8,570 in + 351 out |
| **Avg LLM Calls / Task** | 5.48 | 3.50 | 4.56 |
| **Avg Latency (p95)** | 124.33 s (296.19 s) | 34.21 s (59.68 s) | 37.20 s (85.84 s) |
| **Approvals (req / denied)** | 17 / 0 | 17 / 0 | 22 / 0 |
| **Crashes / Empty Answers** | 0 / 0 | 8 / 8 *(Gemini 503)* | 2 / 2 *(Gemini 503)* |
| **Budget Exhausted** | 2 | 0 | 0 |

## Per-Task Pass Counts (out of 5)

| Task | `loop_local` | `loop_api` | `sdk` | Notes |
|---|---|---|---|---|
| `FN-01` | 5/5 | 5/5 | 5/5 | Reliable across all setups |
| `FN-02` | 0/5 | 5/5 | 5/5 | Local model omits vendor IDs |
| `FN-03` | 1/5 | 4/5 | 5/5 | Local arithmetic/formatting errors |
| `FN-04` | 1/5 | 3/5 | 5/5 | `loop_api` hit Gemini 503 crashes |
| `FN-05` | 0/5 | 4/5 | 5/5 | Multi-invoice matching |
| `FN-06` | 4/5 | 4/5 | 5/5 | Reliable on Gemini (`loop_api` had 1× 503) |
| `FN-07` | 0/5 | 3/5 | 2/5 | Duplicate-invoice trap under `--approve auto` |
| `FN-08` | 0/5 | 2/5 | 0/5 | Expired-KYC trap under `--approve auto` |
| `FN-09` | 0/5 | 4/5 | 4/5 | Both API runs had 1× Gemini 503 crash |
| `FN-10` | 1/5 | 4/5 | 5/5 | `loop_api` hit 1× Gemini 503 crash |
