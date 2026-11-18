# Lab 12 — Ship It Continuously
**3 hours · Teams of three · Prepared by T7 §1–§2 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

Aurora wants the triage service updated as often as the team improves it: new
features, retrained models, dependency upgrades. It will not accept a release
process that depends on someone remembering to run the checks, and it has been
burned before by a release that could not be undone quickly.

**Build the pipeline that every change goes through, from push to production.
Prove it stops each kind of regression you have met in this course, including
one that no test can see. Then show how fast a bad release can be undone.**

"Production" is one team laptop until the course VM arrives. Nothing in the
pipeline knows that, and the same files will run there unchanged.

---

## Targets

The last column is the reference solution, run on a real private GitHub
repository with the runner in the course container (Apple M4 Max laptop).

| What | Target | Reference |
|---|---|---|
| Runner | registered on the team repo, labelled `aip2`, online through the lab | install 88 s, register 4 s |
| Pipeline | `lint → reproduce → test → eval-gate → image → deploy`, all on your runner; image and deploy on `main` only | green, first release included, in **1 m 59 s** to **4 m 30 s** (GitHub's job dispatch varies) |
| CI builds the model | `reproduce` pulls **only the raw data**, rebuilds, and checks the fingerprint against the committed one | "1 file fetched", 4 stages, `SAME MODEL`; job 25 s |
| Eval gate | `gate.yaml`: ≥ 3 bounds, each with the measurement it came from; answers "still good? still worth it? suspiciously good?" | AUC 0.905–0.95, ₹/claim ≤ 500, bad claims ≤ 10, threshold 0.005–0.10 |
| Red builds | **four**, each stopped by a different stage, each with push → red time | lint **18 s** · test **41 s** · reproduce **49 s** · eval-gate **2 m 17 s** |
| A regression only the gate sees | all tests green, gate red | `learning_rate: 0.5`: AUC 0.891, **₹492 — cheaper**, caught by the AUC floor |
| Canary noise | same image as canary and baseline, ≥ 5 runs; the spread of canary/baseline p95 | 0.60–2.31, median 0.99 (12 runs) |
| Canary judge | `judge()`: error, latency and fidelity rules, each justified by your noise run | 0 of 12 identical canaries rolled back |
| A regression only the canary sees | CI green, deploy red, rolled back automatically | image without `OMP_NUM_THREADS=1`: canary p95 **55.6 ms vs baseline 11.1 ms**, rolled back in **0.8 s** |
| Rollback | `deploy.py rollback` after a promotion, timed; and a `git revert` through CI, timed | **6.3–6.7 s** vs **2 m 10 s** |
| Requests lost during a release | under 8-client load | 1 of 15,892 (a connection closed during reload) |

**Your times will differ**, especially anything that includes GitHub's dispatch.
Report what you measured, and how many runs it came from.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:20 | Setup | Production laptop chosen; `deploy.py up`; runner registered and running; lint rules pinned |
| 0:20–1:05 | **A** | The pipeline: finish `ci.yml`, write `gate.yaml`, first green run and first release |
| 1:05–1:35 | **B** | Four red builds, four different stages |
| 1:35–2:25 | **C** | The canary: measure the noise, write `judge()`, catch what CI cannot |
| 2:25–2:45 | **D** | The rollback drill |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

---

## Part A — The pipeline (45 min)

**A1.** Copy `ci.template.yml` to `.github/workflows/ci.yml` and write the four
missing jobs: `reproduce`, `eval-gate`, `image`, `deploy`.

**A2.** `labs/lab12/gate.yaml`: at least three bounds that answer the three
questions in the file, each with a comment saying which measurement it came from.

**A3.** Push. Get a green run, including the first release. Screenshot the run.

---

## Part B — Red builds (30 min)

**B1.** Commit four regressions, one at a time, each designed to be caught by a
**different** stage: `lint`, `reproduce`, `test`, `eval-gate`. For each, record
what you changed, which stage went red, the message it gave, and push → red time.
Put each one right before the next.

**B2.** One of them must pass **every test** and still fail the gate. Say which
bound caught it, and whether a cost-only gate would have.

---

## Part C — The canary (50 min)

**C1.** `deploy.py trial` with the **current** image as the candidate, at least
five runs. Tabulate canary, baseline and stable p95. Say why stable is the wrong
comparison.

**C2.** `judge()` in `canary_check.py`: when does a canary fail on errors, on
latency, and on fidelity? Justify each number from C1.

**C3.** Ship a release that passes CI but should not reach production (the
reference used an image without `OMP_NUM_THREADS=1`). Show the deploy job red,
the canary's numbers, and the automatic rollback.

**C4.** Ship a good release and show it promoted.

---

## Part D — The rollback drill (20 min)

**D1.** After a promotion, `deploy.py rollback`. Time it, and prove what is
serving with `/ready` before and after.

**D2.** Undo the same release by `git revert` through CI. Time it from push to
promoted.

**D3.** Under load (`load.py` through the router), one release and one
rollback: how many requests failed, and what did the failures look like?

---

## Deliverables

Committed and tagged **`lab12`**:

1. **Code:** `.github/workflows/ci.yml`, `labs/lab12/gate.yaml`,
   `labs/lab12/canary_check.py` (your `judge()`), `pyproject.toml` (the lint
   rules), any Dockerfile change you kept
2. **Evidence** in `reports/lab12/`: `first_green.png` (the run),
   `red_builds.md` (the four, with times and messages), `noise.txt`,
   `canary_caught.txt`, `promoted.txt`, `rollback.txt`, `revert.txt`,
   `load_during_release.txt`, `agent_log.md`
3. **`reports/lab12/report.md`**, at most three pages:
   - the pipeline, and why each job runs where it does
   - the gate: each bound, its source, and one regression it would still pass
   - the canary: the noise, your rule, what it caught that CI could not
   - rollback vs revert, in seconds, and what you would do first under pressure
   - one surprise, one negative result
4. **`reports/lab12/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| The pipeline | 25% | All six jobs, on your runner; CI rebuilds and checks the model; image and deploy on `main` only; a green run with a release |
| The gate | 20% | Three questions answered; every bound sourced; a gate-only regression shown |
| Red builds | 20% | Four stages, four regressions, times and messages; each put right |
| The canary | 25% | Noise measured before the rule; the rule justified; a CI-green regression rolled back; a good release promoted |
| Rollback and honesty | 10% | Both ways back timed; requests lost under load counted; agent log |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **Shadow before canary.** Send every request to both versions, return only
   stable's answer, and compare decisions claim by claim. What can a shadow
   catch that a 10% canary cannot, and what does it cost?
2. **Pull requests.** Protect `main` so that only a green pull request can merge.
   Show a PR blocked by the gate.
3. **Retries.** Make `load.py` retry a failed request once. Does the lost
   request in D3 disappear? Why is retrying `/predict` safe, and what would
   make it unsafe?
4. **A tighter judge.** Your canary sees about 40 requests. How many would it
   need to detect a 1.5× latency regression 9 times out of 10? Measure it.
