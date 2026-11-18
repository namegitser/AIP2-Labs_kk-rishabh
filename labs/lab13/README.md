# Lab 13 — Operate It
**3 hours · Teams of three · Prepared by T7 §3–§7 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

Fast-forward. The release you shipped through your Lab 12 pipeline has now run
for a year: months 12 to 23 of the claims data. Its dashboards show a service
that is up and fast. Nobody has checked whether the model is still right. You
replay that year in about fifteen seconds a month.

**Make the service observable, replay its year in production, and build the
monitors that would have told Aurora, month by month, whether the model was
still worth running. Find what changed, when you could first have known, and
what Aurora should do now, in rupees.**

---

## Targets

The last column is the reference solution: the service shipped through the
Lab 12 pipeline on a real GitHub repository, and the year replayed on the
laptop's production stack.

| What | Target | Reference |
|---|---|---|
| Serving dependencies | OpenTelemetry pinned in `[project] dependencies`; `uv lock` | 3 pins, 7 new packages, lock in 5 s; image 896 → **916 MB** |
| v3 service | traces, a decisions counter and a score histogram, a prediction log; contract and guards still pass | 22 / 22; canary vs a v2 baseline **promoted** (p50 7.7 vs 7.6 ms) |
| Overhead | v2 vs v3, back to back, 1 and 8 clients and batches | 1 client within noise (−10% to +3%); **−8 to −14%** at 8; **−6 to −21%** in batches of 50 (three rounds) |
| Live view | dashboard with latency, errors, automation by language, channel mix | 11 panels, provisioned by `observe.py` |
| Replay | months 12–23 through the router, 0 errors | **24,619** claims, 0 errors, 3 m 02 s |
| SLO | p95 ≤ 50 ms, checked per month | breached in **7 of 12** months (client side, ~135 claims/s: the replay compresses a month into seconds, so this is thousands of times Aurora's real 0.023 claims/s; read it as a load test) |
| Monitors | `psi`, `calibration_slices`, `business`, `subgroups`: `test_monitors.py` | 6 / 6 |
| When each fired | first month per monitor, from `monitor.py history` | subgroup **12** · performance **15** · input drift **16** |
| The concept drift | which claims, found without being told where to look | as of 15: tenure 12–24 **−8.8 z**, hernia −6.3, kidney stone −6.2, cataract −4.9, knee replacement −4.5 |
| The input drift | which feature, and whether it matters | channel, PSI 0.10 → **0.76**; reject rate the same in every channel (0.125–0.136 in months 18–23) |
| The subgroup | the gap at the deployed threshold | Hinglish auto-approved at **0.34–0.66×** the English rate (four-fifths rule: fail) |
| The decision | keep, retrain or switch off, in ₹/claim and ₹/year | months 14–23 ≈ **₹575/claim** vs ₹500 for reviewing everything; retraining does not beat ₹500 |

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup | Runner running; `observe.py up`; OpenTelemetry pinned and locked |
| 0:15–0:55 | **A** | Instrument the service, measure the overhead, ship it through the pipeline |
| 0:55–1:20 | **B** | Replay the year; the dashboard; the SLO |
| 1:20–2:15 | **C** | Three monitors; the year, month by month |
| 2:15–2:45 | **D** | The gate on each condition; the decision |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

---

## Part A — Observable (40 min)

**A1.** Pin the three OpenTelemetry packages in `[project] dependencies` and
`uv lock`.

**A2.** In `labs/lab11/app.py`: a counter of decisions with the attributes an
on-call engineer and a fairness review both need, a histogram of scores, spans
around feature computation and prediction, and one prediction-log line per
decision. The contract tests and guards must still pass.

**A3.** The Dockerfile: `telemetry.py` in, and a `/predictions` folder the
service user can write.

**A4.** v2 against v3, back to back: 1 client, 8 clients, batches of 50.

**A5.** Ship v3 through your Lab 12 pipeline. The canary must promote it.

---

## Part B — The year, live (25 min)

**B1.** `replay.py`: months 12–23 through the router, 15 s per month, with
the dashboard open.

**B2.** State an SLO for `/predict` latency and report, per month, whether it
held. If it did not, say what you would change: the service or the SLO.

**B3.** From the dashboard alone, with no outcomes, write down two things that
changed during the year.

---

## Part C — Three monitors (55 min)

**C1–C4.** `psi`, `calibration_slices`, `business`, `subgroups` in
`labs/lab13/monitor.py`: `test_monitors.py` 6 / 6.

**C5.** `monitor_gate.yaml`: every bound, with its source.

**C6.** `monitor.py fetch`, then `monitor.py history`: the table, and the first
month each monitor fired.

---

## Part D — The gate and the decision (30 min)

**D1.** For each monitor, show the report of the month it first fired. For each
alert, classify it: **drift**, **a standing property**, or **a false alarm**,
with the evidence.

**D2.** The month-14 change: which claims, what happened to them, how your
monitor found them, and why the input monitor could not.

**D3.** The decision, as the one-page note a claims manager receives: what
happened, since when, what it costs, what to do now, and what to do next.

---

## Deliverables

Committed and tagged **`lab13`**:

1. **Code:** `labs/lab11/app.py`, `telemetry.py`, `Dockerfile`,
   `Dockerfile.dockerignore`; `labs/lab13/monitor.py`, `monitor_gate.yaml`;
   `pyproject.toml`, `uv.lock`
2. **Evidence** in `reports/lab13/`: `overhead.txt`, `canary_v3.txt`,
   `dashboard.png`, `trace.png`, `replay.txt`, `slo.md`, `history.txt`,
   `asof_<month>.json` for each first alert, `agent_log.md`
3. **`reports/lab13/report.md`**, at most three pages:
   - telemetry vs the prediction log: what each is for, and what each cost
   - the SLO, month by month, and your fix
   - the three monitors: first alert, and drift / standing / false for each alert
   - the month-14 change: which claims, found how
   - **the note to the claims manager** (D3)
   - one surprise, one negative result
4. **`reports/lab13/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| Observable service | 20% | Traces, metrics, prediction log; tests green; shipped through the pipeline; overhead measured |
| Live view and SLO | 15% | Dashboard; an SLO stated and checked month by month; a fix proposed |
| Monitors | 30% | Four functions, tests pass; gate bounds sourced; history with first alerts |
| Diagnosis | 20% | Every alert classified with evidence; the month-14 slice found and explained |
| The decision | 15% | A note a manager could act on, in rupees, with the measurement behind each claim |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **Fix the SLO.** Run the service with two uvicorn workers, replay again, and
   report the SLO per month. What did it cost in memory?
2. **The kill switch.** Make "review everything" a release that goes through
   the pipeline in minutes, without retraining. What should turn it on?
3. **Audit sampling.** In reality the outcome of an auto-approved claim is known
   only if someone audits it. Change `business()` to use a 10% audit sample of
   auto-approved claims. How many months until the cost alert fires now?
4. **An alert that pages.** Turn one monitor into a Grafana alert rule. Which
   one deserves to wake someone up?
