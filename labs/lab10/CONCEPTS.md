# Lab 10 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| The agent loop | every agent task | T6 §1 |
| Context files | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` | T6 §3 |
| Spec-first | Part B | T6 §2 |
| Defect vs spec gap | Part C | T6 §2 |
| Green is not right | Parts A and D | T6 §4 |
| Domain limits vs sample limits | Part A review | T6 §2, T5 §6 |
| Data minimisation | Part D review | T5 §6 |
| Work at startup, not per request | Part D load | T5 §6, §8 |
| Serving dependencies | Part C image | T5 §7 |
| Measuring an agent honestly | the agent log | T6 §5 |

---

## The agent loop

A coding agent is a model in a loop with tools: read a file, edit a file, run a
command, see the result, decide again, until it judges the task done. It knows
only what enters its context, it stops when *its* definition of done is met,
and its closing summary is generated text, not a log of what happened.

---

## Context files

Each tool reads a file from the repository root when it starts: Claude Code
`CLAUDE.md`, Codex `AGENTS.md`, Gemini CLI `GEMINI.md`. Put there what is true
of the repository **for every task**: how to run things, what never to do,
what "done" means. Put in the prompt only what is true of **this** task.

Measured: with the course `AGENTS.md`, all three reference agents ran every
test through `docker compose exec dev`, none tried pip, and none edited a test.
They broke only rules that were not written down (a stray scratch file,
deleted docstrings), which is how the file should grow: **each review finding
is a candidate rule.**

---

## Spec-first

```
brief → SPEC.md → tests (red) → agent → your tests green → client tests → review
```

The spec turns the client's words into decisions: names, types, status codes,
edge cases, exclusions. The tests make the decisions executable, and they are
the only definition of done an agent can check for itself. Written before the
code they describe what it **must** do; written after, only what it **does**.

Measured on this service: with a spec and tests, three agents met the client's
20 acceptance tests first time. From the brief alone, two of them met **16** and
**10**.

---

## Defect vs spec gap

A client acceptance test fails. Open your spec.

| The spec… | It is a… | Fix, in this order |
|---|---|---|
| states the behaviour the client expected | **defect** | the code |
| is silent, or states something else | **spec gap** | the spec → your tests → the code |

The order matters: fixing a gap only in the code leaves the next change free to
break it again. Every brief-only failure in the reference was a gap: response
field names, 400 vs 422, "filing order" read as date order.

---

## Green is not right

Tests are a sample of the spec, and an agent optimises exactly what is
measured. In Part A all three reference agents passed the same 15 tests, and
two had defects no test could see:

- **bounds fitted to the sample**: `claim_amount ≤ ₹20 lakh`, `stay ≤ 30 days`.
  Every historical claim passes; next month's ₹25-lakh claim gets a 422
- **a bound tuned to the test**: `claim_to_si_ratio ≤ 2.0`, chosen because it
  still rejects the test's 3.0. A claim above its sum insured passes

Review the diff, not the summary. One agent summarised its sample-fitted
bounds as "nothing left unverified".

---

## Domain limits vs sample limits

A validation bound should encode what is **impossible or absurd in the domain**
(a ratio of claim to sum insured above 1; a negative amount; an age above 120),
not what is **rare in your sample** (the largest claim you happened to see).
Sample limits turn your history into a production outage the first time the
future is larger than the past. When in doubt, bound loosely and **monitor**
(Lab 13), rather than refuse.

---

## Data minimisation

A service should hold only the data it needs to answer. The extract contains
claim outcomes and free-text diagnoses. The brief forbids *returning* them, and
one reference service loaded and kept all of it in memory anyway. Nothing
leaked, today. But the next change to a response model, a debug endpoint, or a
crash dump can expose whatever is in memory. Read only the columns you serve:
`pd.read_parquet(path, columns=[...])`.

---

## Work at startup, not per request

The history does not change while the service runs, so any work that depends
only on the data (sorting, grouping, indexing, running totals) belongs in the
startup `lifespan`, done once. Measured across the reference services on
`/summary`, all passing the same tests:

| Per request | 8 clients | p95 |
|---|---|---|
| look up a per-policy index built at startup | ~1,400 requests/s | 5–16 ms |
| filter all 45,365 rows with a boolean mask | **309 requests/s** | **35 ms** |

The brief's target is 50 ms. The slow one passes today, with less than a third
of its headroom left.

---

## Serving dependencies

The course container installs every dependency group; the service image
installs only `[project] dependencies`. This service reads parquet, which
needs `pyarrow`, and before Lab 10 `pyarrow` sits in the `train` group. So:
tests green in the container, image crashes on start. All three reference
agents spotted this and moved it, unprompted. Check that yours did, and that it
changed nothing else in `pyproject.toml`.

---

## Measuring an agent honestly

| Measure | Include |
|---|---|
| Time to green | your prompt-writing and your review, not only the agent's run |
| Defects | found by whom: you, your tests, the client, the agent |
| First-pass client acceptance | before you corrected anything |
| Tokens and cost | as the tool reports them. A subscription is not free, only pre-paid |
| One confident error | every reference run ended with a confident summary: check it |

METR's 2025 randomised trial found experienced developers **19% slower** with
AI tools on their own real tasks, while believing afterwards they had been 20%
faster. Measure, or you will believe the feeling.
