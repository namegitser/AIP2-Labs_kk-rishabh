# Lab 10 — Build It with an Agent
**3 hours · Teams of three · Prepared by T6 · Coding agents: required**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep
> [`CODE_GUIDE.md`](CODE_GUIDE.md) and
> [`REVIEW_CHECKLIST.md`](REVIEW_CHECKLIST.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief for the lab;
> [`BRIEF.md`](BRIEF.md) is the client's brief for the service.

---

## The problem

Two jobs today, one measured against the other.

**Part A.** Redo Lab 9 Part A (the claims service contract) with a coding
agent, from the same test file. Compare with your own Lab 9 time log.

**Parts B–D.** Aurora's fraud and triage teams want a **Policy History
service** (`BRIEF.md`). Turn their brief into a spec and a test suite *before*
any agent writes code; have an agent implement it until your tests pass;
containerise it with its data on a volume; then run the **client's acceptance
tests**, which you have not seen, and review everything the agent wrote.

**Measure what the agent is worth to you, including what it costs you to
trust it.**

---

## Targets

The reference column was measured by running Claude Code, Codex CLI and
Gemini CLI on these exact tasks, one run each, with the course `AGENTS.md`, in
the course container. One run each is an anecdote with numbers, not a ranking.

| What | Target | Reference |
|---|---|---|
| `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` at the root | present, filled in, obeyed | all three agents ran every test via `docker compose exec dev`; none tried pip |
| **Part A**: contract with an agent | 15/15, rerun by you; time to green including prompt and review; compared with your Lab 9 log | agents' own time **51 s / 65 s / 87 s**, all 15/15, cost US$0.32 where reported |
| Part A review | at least one finding no test catches | found in 2 of 3: bounds fitted to the sample; a bound tuned to the test's example; a stray scratch file; deleted docstrings |
| **Part B**: `SPEC.md` + your tests | written before any agent code; tests run **red** first | 11 tests; red (errors) with no app |
| **Part C**: your tests | green, rerun by you | 11/11 for all three |
| Part C: client acceptance, first pass | reported; each failure classified **defect or spec gap** | 20/20 for all three, *with a gap-free spec written by the client suite's author* (see below) |
| Part C: client acceptance, final | 20/20 in-process **and** against your container | 20/20 both |
| Image | non-root, health check, **no data inside**, data on a volume | all three: 896 MB, uid 10001, yes, none |
| **Part D**: defect log | every finding, severity, and who found it | reference: 0 test-visible failures, 4 review findings in Part C |
| Cost | tokens and cost per task, as your tool reports them | Part C: US$0.59 (18 turns); 830k tokens (775k cached); 490k tokens (392k cached) |

**Why the reference passed everything first time.** The reference spec was
written by the person who wrote the client's tests, so it had no gaps. Given
**only the brief**, two of the same agents scored **16/20 and 10/20**: every
failure a decision the brief left open. Yours
will. A team whose first client run is 20/20 should say so and explain it. A
team at 14/20 with every failure classified has done the lab properly.

**What the reference review found that no test did** (Part C): one service
kept the whole extract in memory, outcomes and free text included; one checked
404 before 422, against its spec; one swallowed a load error with a `print`;
and one did per-request work that belonged at startup, measured at **4.5×
lower throughput** at 8 clients (309 against about 1,400 requests/s). Look for
the same four things in yours.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup | Agent check, `AGENTS.md`, agent log started |
| 0:15–0:45 | **A** | The controlled comparison: Lab 9's contract, with an agent |
| 0:45–1:25 | **B** | Spec and tests, **no agent** |
| 1:25–2:15 | **C** | Agent implements; image; the client's tests |
| 2:15–2:45 | **D** | Review, defect log, the numbers |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

---

## Part A — The controlled comparison (30 min)

**A1.** On a throwaway branch, reset `labs/lab09/app.py` to the starter and give
the agent the task: finish below the banner until `test_contract.py` is 15/15.

**A2.** Rerun the tests yourself. Review the diff with the checklist. Record
time to green **including** your prompt and your review, tokens and cost.

**A3.** Compare with your Lab 9 Part A time. Then discard the branch.

---

## Part B — Spec and tests, no agent (40 min)

**B1.** `SPEC.md` from `SPEC_TEMPLATE.md`. Every sentence of the brief goes
somewhere: into the spec, or into "decided not to do", or into "open questions".

**B2.** `tests/test_history.py`: the spec, executable. Expected values computed
from the data. **Run it red** and keep the output.

> No agent in Part B: the point is to know what you want before you ask for it.
> You may use an agent to *review* your finished spec for ambiguity, and log it
> if you do.

---

## Part C — The agent builds it (50 min)

**C1.** The agent implements `app.py` until your tests pass, then the image and
the running container with the data on a volume.

**C2.** Now open `client_acceptance/` and run it, in-process and against the
container. Classify every failure: **defect** or **spec gap**. Fix defects, and
fix spec gaps in the **spec first**, then the tests, then the code.

---

## Part D — Review and measure (30 min)

**D1.** `REVIEW_CHECKLIST.md` over the full diff. Every finding goes into
`defects.md`.

**D2.** Load `/summary` with 8 concurrent clients (RUNSHEET §4.2). Report p95
against the brief's 50 ms.

**D3.** The numbers table and three lines for `AGENTS.md`.

---

## Deliverables

Committed and tagged **`lab10`**:

1. `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`; `labs/lab10/SPEC.md`;
   `labs/lab10/tests/`; `labs/lab10/app.py`, `Dockerfile`,
   `Dockerfile.dockerignore`; `pyproject.toml` / `uv.lock` if changed
2. `reports/lab10/`: `agent_log.md`, `defects.md`, `tests_red.txt`,
   `tests_green.txt`, `client_first_pass.txt`, `client_final_inprocess.txt`,
   `client_final_container.txt`, `load.txt`
3. **`reports/lab10/report.md`**, at most three pages:
   - Part A vs Lab 9: the comparison table, and what the speed cost in review
   - the spec: its three hardest decisions
   - client acceptance: first pass, each failure classified, final
   - what review found that no test could have
   - the three lines you would add to `AGENTS.md`
4. **`reports/lab10/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| Spec-first discipline | 25% | Spec and red tests committed **before** the agent's first code commit (the history shows it); every brief sentence accounted for |
| Client acceptance | 20% | 20/20 in both modes at the end; every first-pass failure classified defect / gap, with the fix in the right place |
| Review | 25% | A defect log with findings no test caught; nothing merged that you cannot defend |
| Measurement | 20% | Part A vs Lab 9 with prompt and review time included; tokens and cost; load p95 |
| Honesty | 10% | An agent log written as you went; the confidently-wrong entry; negative results reported |

**Commit order is evidence.** Spec and tests committed before `app.py` exists
is what the first criterion checks. Committing them together at the end scores
zero on it.

---

## Stretch

1. **Two agents, one spec.** Give a second agent the same spec and tests.
   Compare their diffs line by line. Where did they disagree, and who was right?
2. **Spec value.** Give an agent only `BRIEF.md`, no spec and no tests, and run
   the client suite on the result. What did your spec buy? (Reference: 16/20
   and 10/20 from the brief alone, against 20/20 with the spec. Every failure
   was a decision the brief left open.)
3. **Adversarial review.** Ask an agent to review the other agent's diff with
   the checklist. What did it find that you did not, and what did it get wrong?
