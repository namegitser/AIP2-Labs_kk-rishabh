# Lab 13 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container** on the **production laptop**,
in `/workspace`, unless it says otherwise. `git push` is *on your laptop*. The
other two laptops write code (Parts A and C split well) and push it. Coding
agents allowed: the skeptic keeps `reports/lab13/agent_log.md`.

---

## The lab in one line

> The service says it is fine. Find out whether the model is.

---

## Before you sit down

- [ ] Lab 12 finished: `main` green, a release in production, runner registered
- [ ] Lab 13's images pulled on the production laptop (`START_HERE_LAB13.md`)
- [ ] At least 4 GB free on the production laptop (`docker system df`)
- [ ] OVERVIEW read; T7 §3–§6 skimmed

> ⚠️ **The one that will bite you.** Outcomes arrive **one month late**. "As of
> month 15" means inputs up to month 15 and outcomes up to month 14. Every time
> you say "the monitor saw X in month N", check which month's outcomes it had.

---

# 0 · Setup — 15 min

**0.1** Production laptop, two terminals:

```bash
bash labs/lab12/runner.sh run                  # terminal 1: leave it running
```

```bash
mkdir -p reports/lab13                         # terminal 2
python labs/lab12/deploy.py status             # a stable release
python labs/lab13/observe.py up                # add --no-grafana if you skipped the 1.8 GB image
```

> **Checkpoint.** On your laptop: <http://localhost:18300> (Grafana, dashboard
> "Claims triage — production", empty for now), <http://localhost:18090>
> (Prometheus), <http://localhost:18686> (Jaeger). Reference: up in 5 s.

**0.2 — `A1`. The dependencies.** The service image installs only
`[project] dependencies`, so that is where they go (Lab 11's pyarrow lesson).
Add to that list in `pyproject.toml`:

```toml
    "opentelemetry-sdk==1.44.0",                    # Lab 13: telemetry
    "opentelemetry-exporter-otlp-proto-http==1.44.0",
    "opentelemetry-instrumentation-fastapi==0.65b0",
```

```bash
uv lock                          # "Added opentelemetry-…" — about 5 s
```

> You do **not** need to rebuild the course container. Your tests never export
> telemetry, and `opentelemetry-api` is already there (MLflow uses it).

---

# 1 · Part A — observable — 40 min

**1.1 — `A2`.** `cp labs/lab13/telemetry.py labs/lab11/` and read it
(CODE_GUIDE §1). Then, in `labs/lab11/app.py` (CODE_GUIDE §2):

- `telemetry.setup(app)` after `app = FastAPI(...)`; a meter, a tracer, a
  `PredictionLog()`
- a **counter** of decisions, and a **histogram** of scores, with attributes
  (and not one attribute more than you need: CONCEPTS "Cardinality")
- **spans** around computing features and around `predict_proba`
- one **prediction-log line** per decision: the features as the model saw them,
  the score, the decision, the threshold, the model version, `claim_id` and
  `claim_date`

```bash
export MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet
pytest -q labs/lab11/test_contract_v2.py labs/lab11/test_no_skew.py     # 22 passed
ruff check labs/
```

**1.2 — `A3`. The Dockerfile.** `COPY` `telemetry.py` beside `app.py`, allow it
in `Dockerfile.dockerignore`, and create `/predictions` owned by the service
user **before** `USER` (CODE_GUIDE §3).

**1.3 — `A4`. What does it cost?** Build both and compare them back to back
(CODE_GUIDE §4 has the loop). Both arms run with telemetry switched on:

```bash
docker build -q -f labs/lab11/Dockerfile -t claims:v3 .
bash labs/lab13/ab.sh <your v2 image from deploy.py status> claims:v3 | tee reports/lab13/overhead.txt
```

> **Checkpoint.** Reference, three rounds: 1 client **within noise** (−10% to
> +3%); 8 clients **−8% to −14%**; batches of 50 **−6% to −21%**. One round is
> not enough to tell a 5% cost from noise: run two or three (`ab.sh … 3`).

**1.4 — `A5`. Ship it.** Commit, push. The pipeline builds v3 and the canary
compares it with a fresh v2 baseline.

> **Checkpoint.** `verdict: PROMOTE`. Reference: canary p50 7.7 ms, baseline
> 7.6 ms. The canary could not see an overhead the A/B could: why? Copy the
> deploy log → `reports/lab13/canary_v3.txt`.

**1.5** Send a little traffic and look:

```bash
python labs/lab11/load.py --url http://host.docker.internal:18080 --concurrency 4 --seconds 10
```

In Jaeger (<http://localhost:18686>, service `claims-triage`), open one trace:
how long did `features` and `model.predict` take? Screenshot →
`reports/lab13/trace.png`. Reference: 2.75 ms and 7.43 ms of 12.8 ms.

> **Done when:** v3 in production, 22/22, overhead measured, a trace you can read.

---

# 2 · Part B — the year, live — 25 min

**2.1** Clear the log of your test traffic, then open the dashboard **on your
laptop** (<http://localhost:18300>) and replay:

```bash
docker run --rm -v aip2-prod-predictions:/p nginx:1.29-alpine sh -c 'rm -f /p/*.jsonl'
python labs/lab13/replay.py --seconds-per-month 15 | tee reports/lab13/replay.txt
```

> **Checkpoint.** Reference: 24,619 claims, 0 errors, 3 minutes. At 15 s a
> month, the dashboard's time axis reads like a calendar. Screenshot it at
> the end → `reports/lab13/dashboard.png`.

**2.2 — `B2`. The SLO.** Write in `reports/lab13/slo.md`: the objective (for
example, *95% of `/predict` requests within 50 ms*), and for each month from
`replay.txt` whether it held. Reference: breached in **7 of 12** months at about
135 claims/s, about 60% of one worker's capacity. Say whether you would change
the service or the objective, and what it would cost.

**2.3 — `B3`.** From the dashboard alone, with no outcomes, write two things
that changed during the year. Keep the list: Part D checks it.

> **Done when:** the year replayed, the SLO judged month by month, two
> observations written.

---

# 3 · Part C — three monitors — 55 min

**Why.** The dashboard cannot say whether the model is still right. That needs
the prediction log, the outcomes when they arrive, and a reference to compare
with.

Split the four functions across the team (CODE_GUIDE §5). Each has a test:

```bash
pytest -q labs/lab13/test_monitors.py          # 6 failed -> 6 passed as you go
```

**3.1 — `C1`. `psi()`.** CONCEPTS "PSI". Categorical: one bin per value. Numeric:
quantile bins of the reference.

**3.2 — `C2`. `calibration_slices()`.** For every slice with at least 30 claims:
observed rejections, expected (the sum of the scores), and z. CONCEPTS
"Calibration by slice".

**3.3 — `C3`. `business()`.** Lab 8's cost, on one month: reviews at ₹500,
wrongly auto-approved claims at their amount.

**3.4 — `C4`. `subgroups()`.** Automation rate per language and their ratio,
with no outcomes needed; the AUC gap when there are outcomes.

**3.5 — `C5`. The gate.** `labs/lab13/monitor_gate.yaml`: every `null` becomes
a number with a comment saying where it came from. `monitor.py` refuses to run
while any bound is unset.

**3.6 — `C6`. The year.**

```bash
python labs/lab13/monitor.py fetch                         # the log, out of the volume
python labs/lab13/monitor.py history | tee reports/lab13/history.txt
```

> **Checkpoint.** Reference: 24,619 decisions fetched; the history takes 3 s.
> First fired: subgroup **12**, performance **15**, input drift **16**. With
> different bounds your months may differ. Explain why yours do.

> **Done when:** 6/6, a gate with sources, the history table.

---

# 4 · Part D — the gate and the decision — 30 min

**4.1 — `D1`.** For each monitor, the report for the month it first fired:

```bash
python labs/lab13/monitor.py report --as-of 15 | tee reports/lab13/asof_15.json
```

Classify every alert in that report: **drift** (something changed),
**standing** (always true, now noticed), or **false alarm**. Give the evidence
for each. Check your Part B list against it.

**4.2 — `D2`. The month-14 change.** Which claims? What happened to their
outcomes, and to the model's scores for them? Why could no input-drift monitor
have found it? (`analysis.py`-style digging is allowed: the log and the claims
data are both yours.)

**4.3 — `D3`. The decision.** One page, in the report, to the head of claims:

- what happened, and since when, in plain words
- what the model costs now against reviewing everything, per claim and per year
  (2,000 claims a day)
- what to do **today**, and what to do **next**
- what you do not know yet

> Before you write "retrain": the reference retrained on months 0–15 and 4–15,
> chose thresholds on months 16–17 and tested on 18–23. Better AUC, no
> saving: neither beat ₹500 a claim. Check your own recommendation against
> that.

> **Done when:** every alert classified, the slice explained, the note written.

---

# 5 · Show & tell — 15 min

Three teams, three minutes: the first month each monitor fired, one alert you
would page someone for and one you would not, and the note's first sentence.

---

## Deliverables checklist

- [ ] `labs/lab11/app.py`, `telemetry.py`, `Dockerfile`, `Dockerfile.dockerignore`;
      `labs/lab13/monitor.py`, `monitor_gate.yaml`; `pyproject.toml`, `uv.lock`
- [ ] `reports/lab13/`: `overhead.txt`, `canary_v3.txt`, `trace.png`, `replay.txt`,
      `dashboard.png`, `slo.md`, `history.txt`, `asof_*.json`, `agent_log.md`,
      `report.md`, `CONTRIBUTIONS.md`
- [ ] Tagged `lab13` and pushed
- [ ] At the end: `python labs/lab13/observe.py down`. Keep the production stack
      (`deploy.py`) if you have disk to spare; `deploy.py down` otherwise

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| The image crashes: `ModuleNotFoundError: opentelemetry.exporter` | The packages went into a dependency *group*, not `[project] dependencies` |
| No metrics in Prometheus after a minute | The container predates `observe.py up`: re-release, or check `docker inspect <container>` for `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` |
| `PermissionError: /predictions/...` in the container logs | `/predictions` not created, or not `chown`ed to the service user before `USER` |
| The prediction log is empty | The same, or the log only writes when `/predictions` exists and is writable: see `telemetry.PredictionLog` |
| Jaeger: the API at `/api/services` returns 404 | Jaeger 2 dropped that API; use the UI, or `/api/v3/services` |
| A Grafana panel says "No data" | Hover the warning icon: usually a metric name. Check it in Prometheus → Graph first |
| `monitor.py`: "leaves bounds unset" | Every `null` in `monitor_gate.yaml` needs a number |
| `monitor.py fetch`: no prediction log | Nothing has been replayed since v3 was released, or the volume was cleared after |
| `history` shows the same month twice as many claims | You replayed twice without clearing: `load()` keeps the last decision per claim, but clear the log anyway |
| Grafana will not fit on your disk | `observe.py up --no-grafana`; build the same queries in Prometheus → Graph |

---

## The sentence to leave with

> **A dashboard tells you the service is up. Only outcomes tell you the model is
> right, and they come late. Build the monitor that can wait for them.**
