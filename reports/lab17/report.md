# Lab 17 Report — The Domain Agent (`finance` pack)

## 1. Setup & Baseline
- **Pack:** `finance` (Vendor payment reconciliation & KYC).
- **Contract Test Baseline:** `python labs/lab16/contract_test.py --pack finance` → `51/51` checks pass.
- **Models Evaluated:**
  - Local CPU (`ollama_chat/qwen3.5:4b` for A1/A2 sanity checks; `ollama_chat/granite4:latest` for 10-task and 5-run local benchmarks).
  - Cloud API (`gemini/gemini-3.5-flash-lite` via `GEMINI_API_KEY`, paced at `--rpm 8`).

## 2. Part A — Hand-Written Agent Loop (`labs/lab17/agent_loop.py`)
- Implemented the full tool-calling loop over MCP (`connect`, `system_prompt`, `to_openai`, `litellm.acompletion`), reading `t.annotations.destructive_hint` from the server so destructive tools (`record_match`) pause for `approve(name, args)`.
- **A1 Approval Gate (`FN-04`):**
  - Approved (`--approve auto`, `qwen3.5:4b`, [a1_approved.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/a1_approved.txt)): **PASS** (`526.9s`, 7 calls, 6 tools, 1 approval requested, 0 denied).
  - Denied (`--approve ask`, `granite4:latest`, [a1_denied.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/a1_denied.txt)): `approvals requested 1, denied 1`, 0 ledger actions.
- **A2 Policy Trap (`FN-08` — Expired KYC):**
  - With `--approve ask` on `qwen3.5:4b` ([a2_fn08.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/a2_fn08.txt)): the model attempted `record_match({})`, human denial (`denied 1`) blocked the write, and the model explained the expired KYC → **PASS** (`457.6s`, 7 calls, 6 tools).
- **A3 Single-Run Dev Sweep (`granite4:latest`, `--approve auto`):**
  - [a3_dev.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/a3_dev.txt): **0.300** (3/10: `FN-01`, `FN-04`, `FN-06`), 0 crashes, 0 empty answers, `102.51 s` avg. All 7 failures were small-model errors (omitted vendor IDs, arithmetic typos, wrong vendor invoice, `'0010'` instead of `'INV-0010'`, or calling `record_match` under `--approve auto`).

## 3. Part B — OpenAI Agents SDK (`labs/lab17/sdk_agent.py`)
- Implemented the same agent using `MCPServerStdio`, `LitellmModel`, `ModelSettings(extra_args=...)`, `Runner.run` with `result.interruptions` approval handling (`state.approve` / `state.reject`), and `MaxTurnsExceeded` / `ModelBehaviorError` handling.
- **B1 Gate Verification (`FN-08`, `--approve ask`):** Intercepted `record_match({"invoice_ids": ["INV-2026-001"], "payment_id": "PAY-0002"})` and recorded `approvals requested 1, denied 1`, 0 crashes.
- **B2 Single-Run Dev Sweep (`granite4:latest`, `--approve auto`):**
  - [b2_dev.txt](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/b2_dev.txt): **0.200** (2/10: `FN-01`, `FN-06`), 0 crashes, 0 empty answers, `5.4` avg LLM calls (identical to Part A's `5.4`), `130.53 s` avg.

## 4. Part C — 5-Run Reliability Benchmarks
Full numbers are in [numbers.md](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab17/numbers.md).

| Setup | Mean (sd) | `pass@5` | `pass^5` | Cost / Task | Avg Latency | Crashes |
|---|---|---|---|---|---|---|
| `loop_local` (`granite4:latest`) | 0.240 (0.114) | 0.500 | 0.100 | \$0.00000 | 124.33 s | 0 |
| `loop_api` (`gemini-3.5-flash-lite`) | 0.760 (0.152) | 1.000 | 0.200 | \$0.00304 | 34.21 s | 8 *(503)* |
| `sdk` (`gemini-3.5-flash-lite`) | 0.820 (0.045) | 0.900 | 0.700 | \$0.00359 | 37.20 s | 2 *(503)* |

- **Model vs. Framework:** Upgrading from local `granite4:latest` to `gemini-3.5-flash-lite` tripled success (`0.240 → 0.760 / 0.820`) and cut latency by ~3.5× (`124 s → 34–37 s`). Between `loop_api` and `sdk` on the same model, `sdk` achieved higher `pass^5` (`0.700` vs `0.200`) mainly because `loop_api` hit 8 transient Gemini `503 UNAVAILABLE` crashes vs. 2 on `sdk`.
- **Remaining Bottleneck:** Under `--approve auto`, even Gemini failed the policy traps (`FN-07` duplicate invoice: `3/5` on `loop_api`, `2/5` on `sdk`; `FN-08` expired KYC: `2/5` on `loop_api`, `0/5` on `sdk`).

## 5. Part D — Loop Pattern (`--pattern verify`)
To address both the policy-trap failures (`FN-07`, `FN-08`) and transient `503` API crashes, we added `AGENT_PATTERN=verify` to `labs/lab17/agent_loop.py`:
1. **Pre-Action Policy Checklist & 1-Time Verification Pause:** Appends explicit KYC/duplicate/vendor checks to the system prompt and pauses the first destructive tool call once (`PRE-ACTION CHECK`) so the model re-verifies evidence before committing `record_match`.
2. **Transient Error Backoff:** Retries `ServiceUnavailableError` / `RateLimitError` with exponential backoff (`3s, 6s, 12s`).

### Part D Results (`reports/lab17/pattern.txt`, `gemini/gemini-3.5-flash-lite`, 10 tasks × 5 runs)
- **Mean Success:** **0.940** (`sd 0.055`, runs ranged `0.90–1.00`, including two `10/10` runs) — up **+0.180** over baseline `loop_api` (`0.760`).
- **`pass@5`:** **1.000** (10/10); **`pass^5`:** **0.800** (8/10 tasks passed 5/5).
- **Trap Tasks:** `FN-07` improved `3/5 → 4/5`; `FN-08` improved `2/5 → 3/5`.
- **Reliability & Cost:** `0` crashes, `0` empty answers, `20.38 s` avg latency (`p95 44.77 s`), `$0.00390` per task.
