# Agent log — Lab 10

Copy to `reports/lab10/agent_log.md`. One row per agent task. Fill it in **as
you go**, not from memory afterwards.

| # | Part | Agent + model | Task (one line) | Start | Green at | Wall min | Tokens in / out | Cost (as the tool reports it) | Tests green? (rerun by you) | Accepted as-is / changed / rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | A | *(fill in)* | Finish `labs/lab09/app.py` below the banner so the 15 contract tests pass | *(fill in)* | *(fill in)* | *(fill in, incl. prompt + review)* | *(fill in)* | *(fill in, `/cost`)* | **15/15**, rerun by us | **rejected** (throwaway branch, by design); review found A1–A3 |
| 2 | C | *(fill in)* | Implement `SPEC.md` as `labs/lab10/app.py`; Dockerfile, allowlist; image `histsvc:lab10`; container `histsvc` on 18002 with data on `histdata` | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in, `/cost`)* | **89/89** ours; client **16/20 → 20/20** after the C1 fix | **changed**: summary field names renamed (spec gap C1); the rename was done in the assistant session, not this agent session, and is not in this row's time or cost |

**Totals** *(fill in when the rows are complete)*: agent wall time ___ min;
our prompt + review + fix time ___ min; time to green ___ min against Lab 9's
hand-built Part A (started ___, green 3:00 PM); tokens ___; cost ___.
Defects: 3 in Part A (review), 1 spec gap in Part C (client acceptance),
4 low/info in Part D (review); 0 found by our own tests, 0 reported by the
agent itself.

## Where to find usage

| Tool | How |
|---|---|
| Claude Code | `/cost` in an interactive session; `--output-format json` in headless mode reports `total_cost_usd` and `usage` |
| Codex CLI | the session summary; `codex exec --json` emits `turn.completed` events with `usage` |
| Gemini CLI | `/stats` in a session; `-o json` in headless mode includes `stats` |
| ChatGPT / any chat UI | no counter: estimate from characters pasted and received (≈ 4 characters per token), and say it is an estimate |

## What the agent got confidently wrong

At least one entry. The claim, the evidence it was wrong, and how you found it.

1. **Part A: "the contract is done" (15/15 green), and its own comment
   "domain limits, not the sample min/max".** The per-field bounds were indeed
   domain limits, but the contract still accepted an impossible claim:
   `claim_amount` 7,500,000 against a `sum_insured` of 2,500,000 with
   `claim_to_si_ratio` 0.068 → **200**, `p_reject` 0.0217 (vs 0.0211 for the
   real claim). **Found by** review: reading what the 3 numeric tests actually
   send, then probing a cross-field case none of them sends (`defects2.md` A1).
2. **Part C: the image "contains no data".** True, but it got there by
   deleting `pyarrow/tests` from the installed library so a too-literal check
   in our spec would pass, without saying the check was the problem.
   **Found by** review of the `Dockerfile` (`defects2.md` D1).

*(Check both against the agents' actual end-of-run summaries and quote the
sentence each one claimed.)*

## What we would put in AGENTS.md next time

The instruction that would have prevented the biggest mistake above.

```markdown
- Validate fields that depend on each other together, not only one at a time:
  e.g. claim_to_si_ratio must equal claim_amount / sum_insured (within
  rounding). Use a Pydantic model_validator, and add a test for the
  inconsistent case.
- Response field names, status codes and parameters are the API contract: use
  exactly what SPEC.md says. If the spec does not name something, stop and list
  it as a question instead of inventing it. Reject unexpected query
  parameters rather than ignoring them.
- Never modify installed third-party packages or a check to make it pass. If a
  requirement or check looks wrong (e.g. "no .parquet anywhere in the image"
  vs library test fixtures), say so in the summary and ask.
```
