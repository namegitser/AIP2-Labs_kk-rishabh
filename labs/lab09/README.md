# Lab 9 — Serve It, Contain It
**3 hours · Teams of three · Prepared by T5 · Built by hand: no coding agents**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first**: why this lab exists, how to
> approach it, the hints, and the map back to T5. Keep
> [`CONCEPTS.md`](CONCEPTS.md) and [`CODE_GUIDE.md`](CODE_GUIDE.md) open while
> you work, and follow [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is
> the brief.

---

## The problem

Aurora's claims system wants to send a claim over HTTP and get a decision back:
auto-approve or send to an assessor, at the threshold you chose in Lab 8.
Platform Engineering's rule for anything that goes to production: **it ships as
a container image that someone other than its authors can build, run, and
trust**.

**Serve the Lab 8 model behind a precise contract, package it as an image you
would be willing to hand to another team, and measure what it costs to start
and how much it can take.**

---

## Targets

The last column was measured by running the reference solution in the course
container, in a team-repo layout identical to yours.

| What | Target | Reference solution |
|---|---|---|
| Contract, in-process | **15 / 15** | 15 / 15 |
| Contract, against your running container | **15 / 15** | 15 / 15 |
| Malformed input | **422 with a reason, never 500**, all ten cases | 10 / 10 |
| Image size | **under 800 MB**, reported beside the naive image | 698 MB (naive: 2.57 GB) |
| Image user | **not root** | uid 10001 |
| Health | `docker ps` shows **healthy** | healthy at 5.5 s |
| Build context | reported, with what it contains | 320 bytes (naive: 9.5 MB, including the claims data) |
| Cold start, `docker run` → `/ready` | **reported**, 3 runs | 1.2–1.6 s over 6 runs; model load 0.45–0.54 s |
| Load table | c = 1, 8, 32 single, and batch 50 at c = 4: claims/s, p50, p95, p99, errors | see below |
| Knee | identified and explained | between c = 1 and c = 8 |
| A teammate's rebuild | **same fingerprint** in `/metadata`; contract 15 / 15 | same fingerprint |

The reference load table, one uvicorn worker, measured from inside the
course container:

| Mode | Concurrency | Claims/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|
| single `/predict` | 1 | 60.8 | 14.7 | 29.3 | 37.7 |
| single `/predict` | 8 | 81.3 | 96.7 | 114.1 | 162.6 |
| single `/predict` | 32 | 114.1 | 279.5 | 331.9 | 361.5 |
| batch of 50 | 4 | 2,987 | 66.4 | 74.0 | 93.7 |

**Your load numbers are not targets.** They depend on your laptop. What is
graded is that the table is complete, the knee is identified, and the
reasoning about it is right. A slower laptop with a correct analysis gets full
marks.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup | Bundle stage in the pipeline; start your time log |
| 0:15–1:05 | **A** | The contract: `app.py`, 15 tests in-process, `/docs` |
| 1:05–1:55 | **B** | The image: measure the naive one, write yours, run it, test it |
| 1:55–2:30 | **C** | Load: the table, the knee, batching, the real workload |
| 2:30–2:45 | **D** | A teammate rebuilds it: same model? |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

---

## Part 0 — The bundle (15 min)

Add the `operating_point` and `bundle` stages to `dvc.yaml` (given in the
runsheet), `dvc repro`, and look at `artifacts/bundle/metadata.json`. Say in
one sentence why the threshold belongs in the bundle and not in `app.py`.

---

## Part A — The contract (50 min)

**A1.** Write `Claim` and `Batch` (CODE_GUIDE §2). Every category a `Literal`
taken **from the data**; every number bounded; the leak refused.

**A2.** Write `/predict`, `/predict/batch` and `/ready`. The contract suite goes
from 3 / 15 to 15 / 15 in-process.

**A3.** Run the development server and open `/docs` on your laptop. Send one
valid claim and one with `assessor_note_length` from the page. Screenshot the
422.

**A4.** Record, from your time log, how long A1–A2 took to go green.

---

## Part B — The image (50 min)

**B1. The naive image.** Build `Dockerfile.naive` and measure its size, build
time, context size, user, scikit-learn version, and **what is inside `/app`**.

**B2. Your image.** Write `labs/lab09/Dockerfile` and
`labs/lab09/Dockerfile.dockerignore` (CODE_GUIDE §5). Measure the same things.

**B3. Run it.** `docker run -d -p 18001:8000`. Confirm `docker ps` shows
`healthy`. Run the contract suite **against the container**.

**B4. Cold start.** `cold_start.py`, 3 runs.

**B5. The comparison table.** Naive vs yours, one row per measurement, and for
the size difference, **which decision bought how much**.

---

## Part C — Load (35 min)

**C1.** `load.py` at concurrency 1, 8 and 32, single requests. Then a batch of
10 and a batch of 50 at concurrency 4.

**C2.** Identify the knee. Explain it with Little's law, using your own numbers.

**C3.** Explain why batching changes throughput by more than an order of
magnitude **and** lowers p95.

**C4. The real workload.** Aurora files 2,000 claims a day. What is that per
second? How long would your service take to clear a day's claims, one at a
time? What does that tell you about where to spend the next week of
engineering effort?

---

## Part D — Another laptop (15 min)

**D1.** A teammate who has not driven today pulls the repo, runs `dvc repro`,
builds the image, runs it on 18002, and runs the contract suite against it.

**D2.** Compare `/metadata` from both containers. Same `prediction_fingerprint`?
Different image IDs? Explain both.

---

## Deliverables

Committed and tagged **`lab09`**:

1. **Code:** `labs/lab09/app.py`, `labs/lab09/Dockerfile`,
   `labs/lab09/Dockerfile.dockerignore`, the extended `dvc.yaml` and its
   `dvc.lock`
2. **Evidence** in `reports/lab09/`: `contract_inprocess.txt`,
   `contract_container.txt`, `images.txt` (naive vs yours), `cold_start.txt`,
   `load.txt`, `teammate.txt`, `docs_422.png`, and **`timelog.md`**, the
   start and green time for every part, which becomes Lab 10's baseline
3. **`reports/lab09/report.md`**, at most three pages:
   - the contract: your type decisions, and the one you argued about
   - the naive vs slim table, with which decision bought how much
   - cold start, and what it means for a restart
   - the load table, the knee with Little's law, batching, and the C4 sizing
   - the teammate's rebuild: fingerprint vs image ID
   - one surprise, one negative result
4. **`reports/lab09/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| The contract | 25% | 15 / 15 in-process **and** against the container; tight, data-derived types; the leak refused by name |
| The image | 25% | Slim, multi-stage, lockfile-pinned, non-root, healthy, allowlisted context; the naive comparison with a per-decision explanation |
| Measurement | 25% | Cold start ×3; complete load table; knee identified with Little's law; batching explained; C4 sizing done with numbers |
| Reproducibility | 15% | A teammate's rebuild serves the same fingerprint; fingerprint vs image ID explained |
| Honesty and the time log | 10% | Every claim has a number; an honest time log, including the parts that went badly |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **The identical image, elsewhere.** Build for the *other* CPU architecture
   (`docker build --platform linux/amd64` on Apple Silicon, or `linux/arm64`
   on Intel/AMD), `docker save | gzip` it, and have a teammate `docker load`
   and run it. What does it cost, in size and in speed?
2. **More workers.** Run uvicorn with `--workers 4`. What happens to the knee,
   to memory, and to cold start?
3. **Break it on purpose.** Find a request that makes your service return a
   500. Then fix it, and add the case to your own test file (not the provided
   one).
4. **Layer caching.** Change one line of `app.py` and rebuild. How long does it
   take, and which layers were reused? Now put the `COPY app.py` line *before*
   the dependency install and try again.
5. **One thread.** Add `ENV OMP_NUM_THREADS=1` to your image, rebuild, and rerun
   the load table **back to back with the old image** (the same laptop drifts
   between sessions, so only a same-sitting comparison means anything). Explain
   what you see. Hint: how many CPUs does scikit-learn use to score *one* claim?
   The reference measured p95 at one client 23 → 4.5 ms and batch-of-50
   throughput about 3.5k → 9.7k claims/s.
