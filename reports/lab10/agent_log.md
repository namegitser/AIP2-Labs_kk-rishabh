# Agent log — Lab 10

Copy to `reports/lab10/agent_log.md`. One row per agent task. Fill it in **as
you go**, not from memory afterwards.

| # | Part | Agent + model | Task (one line) | Start | Green at | Wall min | Tokens in / out | Cost (as the tool reports it) | Tests green? (rerun by you) | Accepted as-is / changed / rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | A | Codex CLI v0.167.1 (GPT-6.1-Sol low) | Finish `labs/lab09/app.py` contract & endpoints (15/15) | 14:23 | 14:28 (review 14:31) | 8 min total (~5 min agent + ~3 min review; vs ~59 min by hand in Lab 9) | 17,250 (+116,096 cached) / 1,514 | ChatGPT subscription (not reported) | Yes (15/15 in 7.99s) | Reviewed, discarded (throwaway branch) |
| 2 | C (Build) | Codex CLI v0.167.1 (GPT-6.1-Sol low) | Build `labs/lab10/app.py`, `Dockerfile`, `Dockerfile.dockerignore`, build `histsvc:lab10` and run container on port 18002 | 19:40 | 19:50 | 10 min | 45,342 (+668,544 cached) / 4,531 (total: 49,873) | ChatGPT subscription (not reported) | Yes (13/13 in 14.43s) | Accepted; passed 15/20 on first blind client pass |
| 3 | C (Iterate) | Codex CLI v0.167.1 (GPT-6.1-Sol low) | Align schema fields (`policy_start_date`, `claims_total`, etc.), rebuild image and restart container | 23:05 | 23:08 | 3 min | ~27,000 total (context window 27K) | ChatGPT subscription (not reported) | Yes (20/20 in-process in 9.07s; 20/20 container in 9.43s) | Accepted as-is |

## Where to find usage

| Tool | How |
|---|---|
| Claude Code | `/cost` in an interactive session; `--output-format json` in headless mode reports `total_cost_usd` and `usage` |
| Codex CLI | the session summary; `codex exec --json` emits `turn.completed` events with `usage` |
| Gemini CLI | `/stats` in a session; `-o json` in headless mode includes `stats` |
| ChatGPT / any chat UI | no counter: estimate from characters pasted and received (≈ 4 characters per token), and say it is an estimate |

## What the agent got confidently wrong

**The Claim:**
In Part C build, Codex claimed the production container `histsvc` was fully ready and serving, stating:
*"Recreated histsvc on port 18002, mounting histdata read-only. Docker health status was still starting when checked; the live readiness request succeeded."*

**The Evidence It Was Wrong:**
While the local Python server inside the container was running, Codex exited the task while Docker's internal engine reported container status as `(health: starting)` rather than awaiting transition to `(healthy)`. Furthermore, when presented with the Client Acceptance test suite, the initial build failed 5 out of 20 tests (75% pass rate) with HTTP contract field mismatches (`start_date` instead of `policy_start_date`, and `total_claims`/`claims_last_365d`/`amount_last_365d` instead of `claims_total`/`claims_in_last_365d`/`amount_claimed_last_365d`). Codex had declared completion based solely on the 13 local contract tests without checking that the field schema preserved the warehouse extract's canonical parquet column names.

**How We Found It:**
1. Running `docker ps --filter name=histsvc` immediately after Codex's turn revealed the container was still in `starting` phase.
2. Running the client acceptance test suite (`reports/lab10/client_first_pass.txt`) immediately uncovered 5 contract attribute failures.

---

## What we would put in AGENTS.md next time

Add these three explicit, non-negotiable instructions to root `AGENTS.md` / `CLAUDE.md` / `GEMINI.md`:

1. **Schema Preservation:** Always preserve exact upstream data schema column names (e.g. `policy_start_date` from parquet) across all API responses; never rename, alias, or shorten response keys unless the specification explicitly commands an alternative mapping.
2. **Readiness Verification:** When starting or restarting a Docker container with a `HEALTHCHECK`, never terminate a turn while status is `(health: starting)`. Always poll `docker inspect --format '{{.State.Health.Status}}' <container>` until status transitions explicitly to `healthy`.
3. **Precedence Enforcement:** Always implement query parameter validation (returning `HTTP 422`) before executing database or in-memory dictionary lookups (which return `HTTP 404`), ensuring bad queries fail with 422 even for nonexistent identifiers.
