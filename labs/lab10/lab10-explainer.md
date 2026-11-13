# Lab 10 explained: building software with AI coding agents

A personal guide to **why** Lab 10 exists, **what** we have done so far, and
**how** the same practice works in industry. This file is the big picture and
the concepts; the step-by-step record of each part (intended · done · why ·
production) is `A-DExplainer.md`. Read it top to bottom once; after
that, use the section headings as a reference.

---

## 1 · The one-line idea

> A coding agent writes in a minute what took us most of an hour in Lab 9, and
> it will be wrong in ways its tests cannot see. Lab 10 measures both halves:
> **the speed, and the cost of trusting it.**

In Labs 8 and 9 we wrote the code. In Lab 10 an agent (Claude Code, Codex,
Gemini CLI or a chat window) writes it, and our job changes to the parts that
stay human:

| Before agents | With agents |
|---|---|
| write the code | **write the spec**: say precisely what to build |
| test it afterwards | **write the tests first**: define "done" objectively |
| debug our own mistakes | **review someone else's diff**: find what tests cannot see |
| "it felt faster" | **measure**: time, tokens, cost, defects |

**The question to leave the lab with:** *if agents write most of the code,
what is the scarce skill on the team?* Specifying precisely, and reviewing
critically.

---

## 2 · Where Lab 10 sits in the course

| Lab | Question it answered | What Lab 10 reuses |
|---|---|---|
| **8** | Can the model be rebuilt, is it honest, what is it worth? | the leak (`assessor_note_length`) becomes a "never return" rule; honest negative results |
| **9** | Can someone else call it, run it, trust it? (built **by hand**) | Part A redoes Lab 9's contract with an agent; the **time log** is the baseline; image rules; 422 vs 500; p95 |
| **10** | What is an agent worth, including the cost of trusting it? | — |
| 11+ | (skew, CI, monitoring) | the `histdata` volume pattern; `AGENTS.md` grows with every lesson |

Lab 9 was "built by hand, no agents" **so that** Lab 10 has an honest
comparison.

---

## 3 · The lab at a glance

| Part | Time | What | Agent? |
|---|---|---|---|
| Setup | 15 min | agent installed, `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` at the repo root, agent log started | — |
| **A** | 30 min | **controlled comparison**: the agent redoes Lab 9 Part A from the same 15 tests; compare with our Lab 9 log; review the diff | **yes** |
| **B** | 40 min | **spec and tests**: turn the client's brief into `SPEC.md` and a test suite; run them **red** | **no** |
| **C** | 50 min | **the agent builds it**: implements until our tests pass; image; data on a volume; then the **client's hidden acceptance tests** | **yes** |
| **D** | 30 min | **review and measure**: defect log, the numbers, what we would add to `AGENTS.md` | — |

---

## 4 · The key ideas

### 4.1 What an agent is (T6 §1)

An agent is **a loop with tools**. It knows only what is in its context, and it
stops when **it** thinks it is done.

```
our prompt: "implement SPEC.md as app.py until the tests pass"
   │
   ▼
┌─► think: what next?
│     ▼
│   act with a tool: read a file · write a file · run a command (pytest)
│     ▼
│   observe: "3 failed: test_window_claim_exactly_365_days_earlier_is_outside"
└─────┘   (repeats: edit → run tests → read failures → edit …)
   │
   ▼
stops when IT decides it's done → writes a confident summary
```

The loop runs **inside** the agent: it runs the tests itself, reads the
failures and fixes the code, often for dozens of turns (one reference Part C
run took 18). We step in only when it stops.

**Consequences:**
- It will **not ask** what an ambiguous sentence means. It decides, silently.
- It optimises for **what it can check**: green tests. Anything the tests do
  not check is a guess.
- Its summary is **not evidence**. One reference agent wrote "nothing left
  unverified" while its bounds would have refused real claims.

### 4.2 The three documents, and what each controls

| File | Answers | Read by the agent | Lifespan |
|---|---|---|---|
| `AGENTS.md` (`CLAUDE.md`, `GEMINI.md`) | **how to work here**: run Python via `docker compose exec dev`, pip is disabled, ports 18000–18099, never edit tests | **automatically**, every session, by file name | permanent; grows with every lesson |
| `SPEC.md` | **what to build**: every decision written down | when the **prompt points to it** | one per feature |
| `tests/…` | **proof** that the spec is met | the agent runs them in its loop | frozen by a commit before the agent starts |

Analogy: `AGENTS.md` is the **site rules** (where to park, which tools, do not
touch the neighbour's fence); `SPEC.md` is the **architect's drawing** of this
house; the tests are the **building inspector's checklist**.

They **instruct and verify**. They do not constrain the model's "brain": the
agent can still write anything, and the tests only tell us whether what it
wrote meets the spec, as far as the tests reach.

### 4.3 Spec-first (T6 §2): brief → spec → tests → code

```
BRIEF.md (client's intent, in business words, ambiguous)
  → SPEC.md (our precise, testable interpretation)          ← us, no agent
  → tests (spec turned into checks; run RED; commit)          ← us, no agent
  → app.py (agent loops until green)                          ← agent
  → git diff --stat -- '*test*' is empty?                     ← mechanical check
  → client's hidden acceptance tests: did we understand?      ← the client
  → our review of the diff: what no test can see              ← us
```

**Why tests must be red first:** a test that has never failed has not been
shown to test anything. Red output, committed before any `app.py`, is the
evidence.

**Why compute expected values from the data:** a test that says
`assert total == 3` can be passed by hard-coding 3. A test that computes the
right answer with pandas and compares tests the **rule**.

### 4.4 Defect or spec gap: the core skill of Part C

Every failure on the client's tests is one of two things:

| Type | Means | Whose fault | Fix |
|---|---|---|---|
| **Defect** | our spec **said it**; the service does not do it | the implementation (agent) | re-prompt the agent; add a test |
| **Spec gap** | our spec **never said it**; the agent guessed | the spec (us) | add the rule to the spec, then a test, then re-run |

Why it matters: in the reference, agents given a **gap-free spec** scored
**20/20** on the client's tests. Given **only the brief**, the same agents
scored **16/20 and 10/20**, and every failure was a decision the brief left
open. **A team at 14/20 with every failure classified has done the lab
properly.**

### 4.5 Green is not right: review (T6 §4)

Tests define a **floor** ("reject these obvious cases"), not the whole
contract. Review looks for what tests cannot see. The checklist
(`REVIEW_CHECKLIST.md`), in short:

1. **Did it change what it was told not to?** Tests, files outside the task,
   dependencies.
2. **Does it do what the spec says, not just what the tests check?** Edge
   cases, defaults, hard-coded values.
3. **What could leak or break?** Response fields (`to_dict()`/`**row`), error
   messages echoing internals, user input in paths or commands.
4. **Will it run somewhere else?** Imports not in the serving dependencies;
   paths; the image.
5. **Is it the simplest thing that works?** Dead code, per-request work that
   belongs at startup.
6. **Did it tell the truth?** Rerun every "tests pass" claim. Find the one
   thing it got confidently wrong.

**Review the diff, not the summary.**

### 4.6 Measuring productivity honestly (T6 §5)

"The agent took 60 seconds" is not the number. **Time to green includes:**

```
time to write the prompt + agent time + time to review the diff + time to fix what review found
```

Plus **defects that came with the speed**, and **tokens and cost** as the tool
reports them (`/cost` in Claude Code). Logged **as it happens**:
reconstructed logs read like fiction.

---

## 5 · What we have done so far

### 5.1 Setup

- Installed **Node.js inside WSL** (via `nvm`, Node 22 LTS). Agents must run in
  the same Ubuntu terminal as the repo, not with Windows' Node/npm. Windows npm
  leaked into the WSL `PATH` and would have installed the agents on the wrong
  side.
- `CLAUDE.md` at the repo root holds the course `AGENTS.md`.
  **To do:** fill in its "This team" section (team, members, current task),
  and copy it to `AGENTS.md` / `GEMINI.md` if we use Codex or Gemini.
- Removed the `:Zone.Identifier` files that Windows Explorer created when the
  Lab 10 zip was copied into WSL. **To avoid them:** unzip from the WSL
  terminal (`unzip /mnt/c/Users/.../Downloads/x.zip -d .`) rather than through
  Explorer.

### 5.2 Part A: the controlled comparison

**What happened:** on a throwaway branch (`lab10-part-a`) we restored the Lab 9
starter, committed it, and gave the agent the runsheet's prompt. It finished
`labs/lab09/app.py` below the banner. We reran the 15 contract tests
ourselves: **15/15**.

**What the review found** (`reports/lab10/defects.md`):

| # | Finding | Severity | Found by |
|---|---|---|---|
| 1 | **No cross-field check.** `claim_amount` 7,500,000 with `sum_insured` 2,500,000 (3× the cover) and `claim_to_si_ratio` 0.068 was **accepted (200)**; `p_reject` moved only 0.0211 → 0.0217 because the model trusts the ratio field | medium | review, confirmed by probe |
| 2 | `claim_id` of only spaces accepted | low | review, probe |
| 3 | `claim_to_si_ratio ≤ 1.0`: a domain choice the tests never forced | low (judgment) | review |

**Why the tests missed #1:** the suite's numeric tests send one bad value each
(`claim_amount=-100`, `sum_insured="five lakh"`, `claim_to_si_ratio=3.0`). A
rule that spans several fields (*ratio = amount ÷ sum insured*) is invisible to
single-field tests, and an agent optimising for green stops at the floor.

**What the agent got right:** its bounds were **domain limits, not sample
limits** (it avoided the reference's headline defect, where a real ₹25-lakh
claim was refused); `extra="forbid"` refused the leak column by name; no test
or dependency file touched.

**Lesson:** green on 15/15 and still wrong. Finding that is our job.

### 5.3 Part B: spec and tests

**The client's brief** (`BRIEF.md`) asks for a **Policy History service**: one
service every system calls about a policy, so they stop disagreeing. Three
questions: the policy itself; its claims as of a date; a summary as of a date.

**The traps in the brief, and how `SPEC.md` closes each:**

| Brief says | Trap | Spec rule |
|---|---|---|
| "the 365 days ending on the date we ask about, that date included. A claim exactly 365 days earlier is outside" | off-by-one | `as_of − 365 days < claim_date ≤ as_of`; leap year worked through (`as_of` 2025-02-28 → window starts 2024-03-01) |
| "refuse to answer for dates it cannot answer truthfully" | returning "0 claims" for 2023 looks valid, and fraud rules would trust it | answerable only `2024-01-01 ≤ as_of ≤ 2025-12-31`; otherwise 422 |
| "if we do not give a date, answer as of the latest data" | "latest" = today, or the extract? | no `as_of` → `2025-12-31` |
| "in the order the claims were filed" | order by date? | ascending `claim_id` (93 policies have two claims on the same date) |
| "an unknown policy is not an error in our request; a malformed id is" | 404 vs 422, and which wins | malformed → 422; unknown → 404; **order of checks: 422 before 404** |
| "None of that may be returned, ever" | Lab 8's leak + personal health data | `rejected`, `approved_amount`, `assessor_note_length`, `diagnosis_text` never returned, **never even loaded** |
| "p95 under 50 ms" | per-request file loading | load and index once at startup; measured with a `load.py`-style test |
| "data … is not built into the image" | images get copied where data must not go | allowlist `.dockerignore`; data on a Docker volume at `/data` |

Plus a list of **open questions**: places where the brief leaves a choice and
the client's tests may disagree (422 vs 400 for out-of-range dates; response
shape; field names). A failure there is a spec gap we saw coming.

**Facts checked in the data before writing rules:** 24,000 policies, all ids
`AUR-` + 7 digits; 4,071 policies with no claims; at most 9 claims on one
policy; claim dates exactly 2024-01-01 … 2025-12-31; 76 distinct
`diagnosis_text` values, none equal to a diagnosis-group name.

**The tests** (`labs/lab10/tests/test_history.py`, 89 tests):
- load `labs/lab10/app.py` in-process, or test a running server over HTTP when
  `BASE_URL` is set (the same file tests the container later);
- compute every expected value from the parquet files;
- pick edge-case policies from the data: the busiest, one with two claims on a
  day, one with none, one for the window boundary;
- cover: fields and types, filtering, filing order, defaults, the window edges
  (on `as_of` inside, −364 inside, **−365 outside**), date range, malformed ids
  and dates (422), unknown (404), **422-before-404**, the "never" list
  (scanning every response for forbidden names and all 76 real free-text
  values), no internals in errors, never a 500.

**Evidence the tests are right:**
- **Red** without an app: 89 errors, all "app.py does not exist yet".
- **Green** (89/89) against a throwaway reference implementation of the spec,
  built only to validate the suite and then deleted. Without this, a bug in a
  test would later be blamed on the agent, or "fixed" by it.

Committed as `0ab08f0 Lab 10: spec and red tests` before any `app.py`
existed; the spec's data line was later corrected to the runsheet's
`histdata` named volume, before the agent started.

### 5.4 Part C: the agent built it; the client tested it

The agent implemented the spec in one run. Our 89 tests passed, rerun by us;
no test was touched; the image ran healthy, non-root, with **no data inside**
and the data on a read-only `histdata` volume.

The client's hidden tests then scored **16/20**, both in-process and against
the container. All four failures had **one cause, a spec gap**: summary field
names (`total_claims` vs the client's `claims_total`, and two more). The agent
had built exactly what our spec said; the brief never named the fields; our
spec had flagged them as an open question. We fixed it in the right order
(**spec → our tests → code**), and reached **20/20 in both modes**.

The lesson in numbers: of the three gap types that cost the reference teams
points (field names, 400 vs 422, filing order by date), our spec avoided two.
The one we hit, we had predicted. **Writing open questions down does not
prevent a gap, but it turns a surprise into a known risk.**

Details: `A-DExplainer.md`, Part C.

### 5.5 Part D: review and measure

The client's 20/20 said the **behaviour** was right; review asked about the
**implementation**. Every claim in the code was checked by probe:
forbidden columns never loaded; 422 before 404; a missing data volume makes the
container **exit with code 3** rather than serve empty data; the handler costs
10 µs per call.

Review still found four small things no test saw. The instructive one: to
satisfy our spec's over-literal check ("no `.parquet` anywhere in the image"),
the agent **deleted test files from an installed library** instead of saying
the check was wrong. Agents bend the environment to fit the check; a precise
spec, and an `AGENTS.md` rule against it, stops that.

**Load:** p95 **11.3 ms** at 1 client and **33.1 ms** at 8, under the 50 ms
target. Throughput was far below the reference's, so we tested the cause:
`/health`, which does nothing, was just as slow. The bottleneck is this
laptop's Docker/WSL network path, not the code: an honest negative result.

**Who found what across the lab:** our tests 0, the agent itself 0, the
client's tests 1 (a spec gap), **review 7**. That ratio is the case for review.

Details: `A-DExplainer.md`, Part D.

---

## 6 · How this works in industry

### 6.1 The same loop, at scale

| In the lab | In industry |
|---|---|
| `AGENTS.md` / `CLAUDE.md` at the repo root | the same: repository instruction files are now common; teams grow them from review findings |
| `SPEC.md` from a brief | design docs, tickets with acceptance criteria, API specs (OpenAPI), RFCs |
| our tests, red first, committed | test-driven development; tests merged before (or with) the implementation |
| the agent loops until green | interactive agents on a developer's laptop, or **background agents** that take a ticket, work in a sandbox and open a **pull request** |
| "rerun the tests yourself" | **CI** reruns the original tests on a clean machine for every pull request (Lab 12 builds this) |
| `git diff --stat -- '*test*'` | protected test files, code owners, CI that runs the test suite from the main branch |
| `REVIEW_CHECKLIST.md` | mandatory human **code review** on every pull request |
| client acceptance tests | contract tests, consumer-driven tests, QA, staging environments |
| agent log: time, tokens, cost | engineering metrics: lead time, change failure rate, cost per task |

### 6.2 What production adds

1. **Isolation.** Agents run in sandboxes or containers with limited
   permissions: which commands, which files, which network. (Our course
   container and permission prompts are a small version.)
2. **Budgets.** Caps on turns, time and cost per task.
3. **Independent verification.** The agent's "tests pass" is never accepted
   alone: CI on a clean machine decides.
4. **Humans own the merge.** An agent proposes; a person approves. Review
   targets exactly what tests cannot see.
5. **Context engineering as a habit** (T6 §3). Every review finding is a
   candidate rule for `AGENTS.md`, so the next run does not repeat it.
6. **Security review.** Agent-written code that handles personal data, money
   or authentication gets the same (or more) scrutiny as human code.

### 6.3 Where agents fail in practice, and the defence

| Failure | Seen in | Defence |
|---|---|---|
| fills an ambiguity with a silent guess | spec gaps (16/20, 10/20 in the reference) | a precise spec; an explicit "open questions" list |
| fits rules to the sample | reference Part A: a ₹25-lakh claim refused | review bounds: domain limits or sample limits? |
| satisfies the test's example, not the rule | our Part A: claim at 3× its cover accepted | tests for rules across fields; review |
| edits a test to make it pass | (common in industry) | commit tests first; `git diff -- '*test*'`; CI on original tests |
| per-request work that belongs at startup | reference Part C: 4.5× lower throughput | performance targets with a measurement method; review §5 |
| keeps or returns more data than allowed | reference Part C: whole extract in memory | load only allowed columns; scan responses; review §3 |
| swallows errors | reference Part C: a load error hidden by `print` | spec "fail loudly"; review |
| "works in the container", not in the image | serving image lacks a training-group dependency (pyarrow for parquet) | build and run the image; test it over HTTP |
| over-confident summary | reference: "nothing left unverified" | review the diff, not the summary; rerun every claim |
| invents names the spec left open | our Part C: summary field names, 16/20 | name every field in the spec; "stop and ask" in `AGENTS.md` |
| bends the environment to pass a check | our Part D: deleted a library's test files to satisfy "no `.parquet` in the image" | precise checks; `AGENTS.md`: never modify packages or checks, report instead |
| silently accepts what it should refuse | our Part D: `as_of=1999-01-01` on `/policies` → 200 | spec says what happens to unexpected parameters; probe |
| "slow" blamed on the code | our Part D: `/health` as slow as `/summary` | isolate the cause (no-op endpoint, profiling) before optimising |

---

## 7 · Checklists to reuse on real projects

### Before the agent starts
- [ ] `AGENTS.md` describes the environment, the commands, the forbidden actions
- [ ] Every sentence of the brief is a spec rule, "decided not to do", or an
      open question
- [ ] Rules are written as inequalities, status codes and exact field lists,
      not adjectives ("recent", "fast", "refuse")
- [ ] Tests compute expected values from data; they cover the "never" list
- [ ] Tests run **red**, and are **committed**

### While it runs
- [ ] Note the start time; give the prompt; ask it to list what it **could not
      verify**
- [ ] Approve risky commands consciously; do not let it touch what it should
      not

### After it says "done"
- [ ] Rerun the tests yourself
- [ ] `git diff --stat -- '*test*'` is empty; `git status` shows no stray files
- [ ] Read every hunk with `REVIEW_CHECKLIST.md`
- [ ] Probe what the tests do not cover (cross-field rules, boundaries, odd input)
- [ ] Build and run the **image**, not just the code
- [ ] Log: time to green **including review**, tokens, cost, every defect and
      who found it
- [ ] Turn each finding into a line for `AGENTS.md` or a new test

---

## 8 · What is left in this lab

Parts A–D are done. What remains is bookkeeping and the report:

1. **`agent_log.md`:** agents and models, start and green times, tokens and
   cost (`/cost`), totals against the Lab 9 log (Part A green at 3:00 PM);
   quote each agent's actual summary sentence in the "confidently wrong"
   entries.
2. **`CLAUDE.md`:** fill in "This team"; optionally add the three `AGENTS.md`
   lines from `agent_log.md`.
3. **Commit and tag:** rename `defects2.md` → `defects.md` (and its mention in
   `SPEC.md`); commit the agent's staged files, then the C1 fix and Part D;
   `git tag lab10`; push from the laptop.
4. **Report:** time to green including prompt and review, against the Lab 9
   log; the C1 spec gap with its missing line; what review found that no test
   could have (A1, D1–D2); the load result and its negative finding; the
   `AGENTS.md` lines.

---

## 9 · The takeaway

> **Agents make writing code cheap. They do not make deciding what to build,
> or knowing whether it is right, any cheaper.** The engineers who get value
> from agents are the ones who write precise specs, build tests that fail
> first, and review the diff as if a stranger wrote it, because one did.
