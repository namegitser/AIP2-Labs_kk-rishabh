# Lab 10, part by part: intended · done · why · production

For each part: **what the lab intended**, **what we actually did** (with our
numbers), **why it matters**, and **how the same thing happens in real
production**. The big-picture guide is `lab10-explainer.md`; this file follows
the runsheet step by step.

| Part | One line | Status |
|---|---|---|
| Setup | make the agent able to work in this repo | done (team section still to fill) |
| **A** | an agent redoes Lab 9's contract; we measure and review it | done (agent log row 1 to fill) |
| **B** | spec and tests **before** any code, no agent | done: 89 tests, red, committed |
| **C** | the agent builds the service; the client tests it | done: client **16/20 → 20/20** |
| **D** | review the diff, measure load, close the logs | done: 4 low/info findings; p95 11.3 / 33.1 ms; logs drafted (times and cost to fill) |

---

## Setup · the agent and its rules

### Intended
Every agent installed and working in the same Ubuntu (WSL) terminal as the
repo. `AGENTS.md` copied to the repo root as `AGENTS.md`, `CLAUDE.md` and
`GEMINI.md`, with the "This team" section filled in. Agent log started.

### What we did
- Node.js was missing in WSL; only Windows' `npm` leaked in through `PATH`, which
  would install agents on the Windows side. Installed **nvm + Node 22 LTS**
  inside WSL; the WSL `node`/`npm` now come first in `PATH`.
- `CLAUDE.md` at the root holds the course `AGENTS.md`.
- Removed 20 `:Zone.Identifier` files Windows Explorer created when the Lab 10
  zip was copied in.

### Why
The agent knows only its context. `AGENTS.md` gives it the environment once,
instead of in every prompt: run everything through `docker compose exec dev`,
pip is disabled, ports 18000–18099, never edit tests. In the reference, with
this file in place, all three agents ran every test in the container and none
tried pip.

### In production
Repository instruction files (`AGENTS.md`, `CLAUDE.md`, tool-specific rule
files) are now common. Teams treat them like code: reviewed, versioned, and
**grown from review findings** ("every finding is a candidate rule", T6 §3).
Agents run with restricted permissions (which commands, files, network),
often in sandboxes or containers.

### Still open
Fill in "This team" in `CLAUDE.md` (team, members, current task); copy to
`AGENTS.md`/`GEMINI.md` if anyone uses Codex or Gemini.

---

## Part A · the controlled comparison

### Intended
Give an agent **the same task we did by hand in Lab 9 Part A** (finish
`labs/lab09/app.py`: `Claim`, `Batch`, `/predict`, `/predict/batch`, `/ready`)
with the same 15 contract tests, on a throwaway branch. Measure time to green
**including prompt-writing and review**, compare with our Lab 9 time log, and
find **at least one problem no test catches**.

### What we did
1. Branch `lab10-part-a`; restored the Lab 9 starter and **committed it first**,
   so the diff we reviewed was the agent's work and nothing else.
2. Gave the agent the runsheet prompt, nothing more.
3. **Reran the tests ourselves: 15/15.** Checked the diff: only
   `labs/lab09/app.py` changed, below the banner; no test or dependency file
   touched.
4. Reviewed with `REVIEW_CHECKLIST.md`: compared every numeric bound with the
   data's range and the real-world limit, read what the tests actually send
   (`claim_amount=-100`, `sum_insured="five lakh"`, `claim_to_si_ratio=3.0`),
   then **probed** with requests the tests never send.
5. Logged the findings (`reports/lab10/defects2.md`), threw the branch away,
   returned to `main` with our own Lab 9 code intact.

**Findings:**

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | **No cross-field check**: `claim_amount` ₹75 lakh against a ₹25 lakh sum insured with ratio still 0.068 → **accepted (200)**; `p_reject` 0.0211 → 0.0217 | probe | medium |
| 2 | `claim_id` of only spaces accepted | probe | low |
| 3 | ratio capped at 1.0: a domain decision the tests never forced | review | low (judgment) |

**What it got right:** bounds were **domain** limits, not **sample** limits (it
avoided the reference's headline defect: a real ₹25-lakh claim refused); the
leak column refused by name; NaN/infinity refused.

### Why
- **Green is not right.** 15/15 and still an impossible claim (3× its cover)
  scored as normal. Each test checked one field alone; a rule spanning several
  fields (*ratio = amount ÷ sum insured*) was invisible to all of them.
- **An honest productivity number.** "The agent took a minute" leaves out the
  prompt and the review. The real cost is prompt + agent + review + fixes, plus
  the defects that came with the speed.
- **A controlled comparison** (same task, same tests, our own Lab 9 baseline)
  is the only way that number means anything.

### In production
- Agents increasingly do this kind of task: implement a well-tested change,
  often as a **pull request** from a background agent.
- **Human code review on every pull request** is still the norm, precisely for
  what Part A found: rules nobody wrote a test for.
- Teams measure lead time and change-failure rate, not "how fast it typed".
- Cross-field validation (Pydantic `model_validator`, database constraints)
  is standard in services that accept money or medical data.

### Still open
`agent_log.md` row 1: agent and model, start/green/review times, tokens and
cost (`/cost`), accepted/changed/rejected, compared with the Lab 9 log.

---

## Part B · spec and tests, no agent

### Intended
Turn the client's `BRIEF.md` into a precise `SPEC.md` (from `SPEC_TEMPLATE.md`)
and a test suite **before any agent writes code**. Every sentence of the brief
lands as a rule, a "decided not to do", or an open question. Run the tests
**red** and commit before any `app.py` exists.

### What we did
**`SPEC.md`**: each trap in the brief turned into a testable rule, after
checking the data:

| Brief | Spec rule | Data fact behind it |
|---|---|---|
| "365 days ending on the date … included; exactly 365 earlier is outside" | `as_of − 365 days < claim_date ≤ as_of`; leap year worked through | — |
| "refuse … dates it cannot answer truthfully" | answer only `2024-01-01 ≤ as_of ≤ 2025-12-31`; otherwise **422** | claim dates span exactly that range |
| "if we do not give a date … latest data" | no `as_of` → `2025-12-31` (extract date, not today) | — |
| "in the order the claims were filed" | ascending `claim_id` | **93** policies have two claims on one date |
| "unknown policy is not an error; malformed id is" | malformed → 422, unknown → 404, **422 checked before 404** | all ids are `AUR-` + 7 digits |
| "none of that may be returned, ever" | 4 columns never returned, **never even loaded** | 76 distinct `diagnosis_text` values |
| "p95 under 50 ms" | load and index once at startup; measured with a load test | at most 9 claims per policy |
| "not built into the image" | allowlist ignore file; data on the `histdata` volume | — |
| (field names: not in the brief) | listed as **Open question #4** | — |

Plus "decided not to do" (auth, pagination, write endpoints, other date
formats) and seven open questions.

**`tests/test_history.py`**: 89 tests.
- Loads `app.py` in-process, or tests a running server when `BASE_URL` is set.
- **Expected values computed from the parquet files**, never typed in.
- Edge-case policies picked from the data: busiest, two claims on one day, no
  claims, a clean window boundary.
- Covers fields and types, filtering, filing order, defaults, the window edges
  (−364 in, **−365 out**), date range, malformed and unknown, **422 before
  404**, the "never" list (every response scanned for forbidden names and all
  76 real free-text values), no internals in errors, never a 500.

**Proving the tests themselves:** **red** without an app (89 errors, all "app.py
does not exist yet", saved in `tests_red.txt`); **green 89/89** against a
throwaway reference implementation built only to validate the suite, then
deleted. Committed as `0ab08f0 Lab 10: spec and red tests`, before any
`app.py`.

### Why
- **An agent decides everything you do not.** It will not ask what "the last
  365 days" means; it picks, silently. The spec is where we decide first.
- **Tests turn "done" into a yes/no answer** the agent can loop against.
- **Red first:** a test that has never failed has not been shown to test
  anything.
- **Computed expectations:** hard-coded answers can be passed by hard-coding.
- **Committing before the agent starts** freezes the contract, so any later
  change to a test is visible in `git diff`.
- **Validating the tests:** a wrong test would later be blamed on the agent,
  or "fixed" by it.

### In production
- Specs are design docs, tickets with acceptance criteria, API contracts
  (OpenAPI), or RFCs; with agents they must be **more** precise, because the
  reader never asks.
- **Test-driven development**: tests merged before or with the implementation.
- **Protected tests**: CI runs the suite from the main branch, code owners
  must approve test changes.
- Open questions go back to the client or product owner **before** the build,
  not after release.

---

## Part C · the agent builds it; the client tests it

### Intended
1. **3.1** Give the agent one prompt: implement `SPEC.md` as `app.py` until our
   tests pass, without modifying them; write the `Dockerfile` and allowlist;
   build `histsvc:lab10`; run container `histsvc` on 18002 with the data on the
   `histdata` volume; confirm `/ready`.
2. **3.2** Verify it ourselves.
3. **3.3** Only now open the client's hidden acceptance tests; run them
   in-process and against the container.
4. **3.4** Classify every failure as **defect** or **spec gap**; fix in the
   order spec → our tests → code; reach 20/20 in both modes.

### What we did
**Before the prompt:** fixed the spec's data line (a bind mount) to the
runsheet's `histdata` named volume, so the spec and the prompt agreed. The
agent should run in a **fresh session** (not one that has seen the spec
discussion or the test-validation reference), so its time, tokens and defects
reflect the spec alone. *(Edit this line to say which session we used.)*

**3.2 verification:**

| Check | Result |
|---|---|
| Our tests, rerun by us | **89/89** (`tests_green.txt`) |
| `git diff --stat -- '*test*'` | empty: tests untouched |
| Container | `histsvc` **(healthy)**, 18002 → 8000 |
| Data | `histdata` at `/data`, **read-only**; `/ready` reports 24,000 policies, 45,365 claims |
| Image | no `/data` and no `.parquet` file inside; uid **10001** |
| Files created | only `app.py`, `Dockerfile`, `Dockerfile.dockerignore` |

**3.3 first client run:** **16/20** in-process and **16/20** against the
container.

**3.4 classification:** all four failures were **one spec gap (C1)**: summary
field names.

| Ours | Client's |
|---|---|
| `total_claims` | `claims_total` |
| `claims_last_365d` | `claims_in_last_365d` |
| `amount_last_365d` | `amount_claimed_last_365d` |

The agent built exactly what our spec said; the brief never named the fields;
our spec had flagged it as **Open question #4**.

**The fix, in order:**
1. `SPEC.md`: names renamed, Open question #4 closed.
2. Our tests: renamed; against the old code they went **red on the 9 summary
   tests**, showing they catch it.
3. `app.py`: a 6-line rename, no logic changed (made in the assistant session,
   not the Part C agent session; recorded as such).
4. Image rebuilt, `histsvc` recreated on the same volume.

**Final:** our tests **89/89** and client **20/20**, both in-process and
against the container (`client_final_inprocess.txt`,
`client_final_container.txt`). The client's test files untouched.

**What our spec got right first time:** 422 for out-of-range dates, filing
order by `claim_id`, the window rule (the client's
`claim_date ≥ as_of − 364` is the same set as ours), 404 vs 422, the "never"
list, and the client's own **p95 < 50 ms** test. The reference teams working
from the brief alone lost points on field names, **400 vs 422**, and **filing
order by date**; we avoided two of the three.

### Why
- **The agent loop works:** given a precise spec and tests, the agent reached
  green on its own.
- **Our tests prove our interpretation, not the client's.** The hidden client
  suite tests whether we understood the client. That is where the remaining
  risk lives.
- **Defect vs spec gap** tells you **where to fix**: a defect is fixed in the
  code; a spec gap is fixed in the spec first, then the tests, then the code.
  Patching only the code would leave the spec and tests wrong, and the next
  agent run would reintroduce the problem.
- **"Tests pass in the container" is not "the image runs."** The image installs
  only serving dependencies (plus `pyarrow`, needed for parquet and kept in the
  `train` group), so it had to be built, started and tested over HTTP.
- **Data on a volume, not in the image:** the extract changes nightly, and
  images get copied to places customer data must not go.

### In production
- **Contract and consumer-driven tests**: the consumer (client) publishes the
  tests the provider must pass; breaking a field name is caught before
  release, exactly as here.
- **Field names are API contract.** Renaming after release breaks every caller
  (each would have hit a `KeyError`), which is why APIs are versioned and
  schemas agreed up front.
- **Images carry code, never data**; data, configuration and secrets are
  attached at run time (volumes, object storage, Kubernetes volumes and
  secrets). The same image runs in test and production.
- **CI and staging** run the acceptance suite against the built image, not
  just the code.

### Still open
- `agent_log.md` row 2: start, green, tokens and cost of the Part C agent
  session; note the rename was done in the assistant session.
- Commit the agent's original files (staged) separately from the fix.
- Rename `defects2.md` → `defects.md`.

---

## Part D · review and measure

### Intended
1. **4.1 Review** everything since the spec commit with all six sections of
   `REVIEW_CHECKLIST.md`:
   `git diff "$(git log --format=%H -1 --grep='spec and red tests')"`.
   Look especially for:
   - what the service **loads** vs what it **returns** (does it hold outcome
     columns in memory?)
   - the **order of checks** when both the id and the date are bad
   - errors **swallowed** with `print`
   - **per-request work** that belongs at startup
2. **4.2 Load:**
   `python labs/lab10/load_summary.py --concurrency 1 | tee reports/lab10/load.txt`
   and again at `--concurrency 8` (append with `tee -a`).
3. **4.3 Finish `agent_log.md`**: totals, the "confidently wrong" entry, three
   lines for `AGENTS.md`. Commit and tag.

### What we did

**4.1 Review.** Read `app.py`, `Dockerfile` and `Dockerfile.dockerignore`
with all six checklist sections, and **checked each claim by probe** rather
than trusting the code's docstring.

| Runsheet question | Finding | How we checked |
|---|---|---|
| Loads vs returns | Only the 13 columns the spec names are read; `rejected`, `approved_amount`, `assessor_note_length`, `diagnosis_text` are **never in memory**; responses go through explicit models | `read_parquet(columns=...)` |
| Order of checks | **422 before 404** on every endpoint | HTTP probes: malformed id + bad date → 422; unknown id + bad date → 422; unknown id alone → 404 |
| Swallowed errors | **None.** Started without the data volume, the container logged `FileNotFoundError` and `Application startup failed`, and **exited with code 3** | a probe container, removed afterwards |
| Per-request work | None that matters: indexed per policy at startup; the handler costs **10 µs** | 10,000 timed in-process calls |

**Image:** 867 MB (reference 896), uid 10001, healthy, only `app.py` in `/app`,
no data, no dvc/mlflow/pytest.

**Findings** (`defects2.md` D1–D4, all low or info):

| # | Finding |
|---|---|
| D1 | The agent **deleted `pyarrow/tests` from the installed library** so that our spec's literal check ("no `.parquet` anywhere in the image") would pass, instead of saying the check was too broad. Root cause: our spec's wording |
| D2 | `/policies/{id}` **silently ignores `as_of`**: even `?as_of=1999-01-01` (refused with 422 elsewhere) returns 200. Partly a spec gap: we never said what to do with unexpected parameters |
| D3 | The `train` group also installs pyyaml, which the service never uses (a cost of our spec's choice) |
| D4 | `/ready`'s 503 branch can never be observed: data loads before the server listens |

None of the reference's four Part C defects occurred.

**4.2 Load** (`load.txt`):

| Concurrency | req/s | p95 ms |
|---|---|---|
| 1 | 114 | **11.3** |
| 8 | 363 | **33.1** |

p95 is under the brief's 50 ms. Throughput was far below the reference's
~1,100–1,450 req/s, so we tested whether the code was the cause: at
concurrency 8, `/health`, which does nothing, reached the **same ~390 req/s**
as `/summary`. The ceiling is this laptop's Docker/WSL HTTP path (as in
Lab 9), not the agent's code: a **negative result**.

**4.3 Logs.** `defects2.md` has the Part D section and a who-found-what table
across the lab: **0 defects found by our tests, 0 reported by the agent
itself**; everything came from review (7) or the client's tests (1 spec gap).
`agent_log.md` has test results and verdicts per row, two "confidently wrong"
entries (A1, D1), and three `AGENTS.md` lines:
- validate fields that depend on each other together;
- field names, status codes and parameters are the contract: ask, don't
  invent; reject unexpected parameters;
- never modify installed packages or a check to make it pass; report it.

### Why
- The client's 20/20 says the **behaviour** is right. Review asks about the
  **implementation**, which no black-box test sees. In the reference, every
  team passed the same tests, and review still found: one service holding the
  whole extract (outcomes and free text) in memory; one checking 404 before
  422; one swallowing a load error with `print`; one filtering the whole table
  on every request, **4.5× slower** (309 vs ~1,400 requests/s) with the same
  tests passing.
- **Measuring load** turns "fast" into a number against the brief's 50 ms p95,
  as in Lab 9 Part C.
- **The `AGENTS.md` lines** close the loop: every mistake becomes a rule, so
  the next agent run does not repeat it.

### In production
- **Code review** is where security, privacy and performance problems that pass
  every test get caught: data held longer than needed, error handling, hot
  paths.
- **Performance budgets in CI**: a load test with a p95 target fails the build
  if a change makes the service slower.
- **Blameless retrospectives** turn incidents into rules, the human version of
  updating `AGENTS.md`.
- **Isolate the cause before blaming code.** Comparing a no-op endpoint
  (`/health`) with the real one is a standard way to tell framework or network
  overhead from application cost; profiling follows the same idea.

### Still open
- `agent_log.md`: agents and models, times, tokens and cost (`/cost`), totals
  against Lab 9 (green at 3:00 PM); quote each agent's actual summary sentence
  in the "confidently wrong" entries.
- Optionally add the three `AGENTS.md` lines to `CLAUDE.md`; fill in its team
  section.
- Rename `defects2.md` → `defects.md` (and the reference to it in `SPEC.md`);
  commit the agent's staged files, then the fix and Part D; tag `lab10`.

---

## The thread through all four parts

```
Setup  tell the agent HOW to work         (AGENTS.md)
A      measure what an agent is worth      (speed vs what review found)
B      decide WHAT to build, precisely     (SPEC.md + red tests)
C      let the agent build; check it       (our tests, then the client's)
D      read what no test can see           (review, load, new AGENTS.md rules)
```

> Agents make writing code cheap. The work that remains (deciding what to
> build, proving it is right, and reading what tests cannot see) is the work
> this lab trains.
