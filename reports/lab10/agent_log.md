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

At least one entry. The claim, the evidence it was wrong, and how you found it.

## What we would put in AGENTS.md next time

The instruction that would have prevented the biggest mistake above.
