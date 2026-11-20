# Lab 13, part by part: what · why · how · production

This file walks Lab 13 ("Operate It") from setup to Part D. For each part it
covers **what** the lab asks, **why** it matters, **how** it works (down to the
formulas the monitors compute), what **we** have measured so far, and **how the
same thing is done in industry**.

Sources: `OVERVIEW.md`, `README.md`, `CONCEPTS.md`, `CODE_GUIDE.md`,
`RUNSHEET.md`, `START_HERE_LAB13.md`, the provided code in `labs/lab13/`, our
instrumented `labs/lab11/app.py`, and our evidence in `reports/lab13/`.

**Numbers.** "Ours" means measured by our team and saved in `reports/lab13/`.
"Reference" means the course's reference solution (README targets), used where
we have no measurement yet. The two are never mixed in one claim. Our laptop
(WSL) is far slower than the reference's, so compare **ratios and months**,
not milliseconds.

| Part | One line | Status (20 Nov 2026) |
|---|---|---|
| Setup | runner running; Prometheus + Jaeger + Grafana; OpenTelemetry pinned | OTel pinned in `[project] dependencies`, locked (commit `777f70d`) |
| **A** | instrument the service, measure the overhead, ship v3 through the pipeline | A1–A4 done (`overhead.txt`, 2 rounds); v3 pushed, but **`canary_v3.txt` and `trace.png` not saved yet** |
| **B** | replay months 12–23; SLO month by month; two observations from the dashboard | not started |
| **C** | four monitor functions, the gate's bounds, the year's history | not started (functions raise `NotImplementedError`; every bound `null`) |
| **D** | classify every alert; explain the month-14 change; the decision in rupees | not started |

---

## 0 · The big picture in five sentences

1. The model was trained on months 0–11; in production it sees months 12–23
   (24,619 claims), which we **replay** through the real router, 15 s per month.
2. **Telemetry** (traces and metrics) says whether the **service** is healthy
   right now; a **prediction log** plus **outcomes that arrive one month late**
   is the only way to say whether the **model** is still right.
3. During the year the world changes twice: **channel mix** shifts loudly
   (customers move to the app) but does not matter, while in **month 14** a
   change quietly alters what the scores mean for some claims (**concept
   drift**), which no input monitor can see.
4. A third problem was true from day one: Hinglish claims are auto-approved at
   a fraction of the English rate. That is not drift, it is a **standing
   property** of the model.
5. The job is to build the three monitors, a gate over them, classify each
   alert as **drift / standing / false alarm**, and end with **a decision in
   rupees**: keep, retrain or switch off.

```
 replay.py ──► router :18080 ──► claims-triage v3 (Lab 12 pipeline)
                                   │ OTLP push every 5 s          │ one JSON line per decision
                                   ├─► Prometheus :18090 (metrics) └─► /predictions volume (prediction log)
                                   └─► Jaeger :18686 (traces)               │
                       Grafana :18300 (dashboard, SLO)          monitor.py fetch → load()
                                                                 + claims outcomes, ONE MONTH LATE
                                                                 → psi · calibration_slices · business · subgroups
                                                                 → monitor_gate.yaml → alerts per month
```

---

## Setup · the stack and the dependencies

### What
- Runner running (Lab 12), a stable release in production (`deploy.py status`).
- `observe.py up` starts Prometheus (`:18090`), Jaeger (`:18686`) and Grafana
  (`:18300`, optional, 1.8 GB) on the production network.
- **A1**: pin three OpenTelemetry packages in `[project] dependencies`, then `uv lock`.

### Why
- **The service image installs only `[project] dependencies`**: Lab 11's pyarrow
  lesson again. Put OTel in a dependency *group* and the in-process tests pass
  while the image crashes with `ModuleNotFoundError: opentelemetry.exporter`.
- **Exact pins** (`==1.44.0`, `==0.65b0`): the instrumentation package is still
  beta (`b0`), and telemetry libraries change often. A floating version could
  change behaviour in the next image build with no code change.

### Ours
`pyproject.toml` lines 17–19: `opentelemetry-sdk==1.44.0`,
`opentelemetry-exporter-otlp-proto-http==1.44.0`,
`opentelemetry-instrumentation-fastapi==0.65b0`; `uv.lock` updated (+133 lines)
in commit `777f70d`. (Reference: 3 pins, 7 new packages, image 896 → 916 MB.)

### In production
- An **OpenTelemetry Collector** usually sits between services and backends (as a
  sidecar or agent): it batches, retries, samples, strips sensitive attributes,
  and fans out to several backends, so the service only knows one endpoint.
- Backends: Prometheus / Grafana Mimir / Thanos for metrics; Jaeger, Grafana
  Tempo, Zipkin for traces; or a vendor (Datadog, New Relic, Honeycomb, Grafana
  Cloud) that accepts OTLP. The point of OpenTelemetry is that **the service is
  instrumented once and the backend can change**.

---

## Part A · Observable (A1–A5)

### What
- **A2**: in `labs/lab11/app.py`, add a **counter** of decisions, a **histogram**
  of scores, **spans** around feature computation and prediction, and **one
  prediction-log line per decision**. Contract and guards must still pass (22/22).
- **A3**: Dockerfile: `telemetry.py` in; a `/predictions` folder owned by the
  service user, created **before** `USER app`.
- **A4**: v2 against v3, back to back: 1 client, 8 clients, batches of 50.
- **A5**: ship v3 through the Lab 12 pipeline; the canary must promote it.

### Why: telemetry vs the prediction log

| | Telemetry | Prediction log |
|---|---|---|
| Question | is the **service** healthy right now? | is the **model** still right? |
| Grain | aggregated: counts, rates, histograms | one line per decision: inputs, score, decision, version |
| Age | seconds | read weeks later, when outcomes arrive |
| Reader | dashboard, alert, the person on call | a batch job (`monitor.py`) |
| Store here | Prometheus (metrics), Jaeger (traces) | JSON lines on a Docker volume |

**You need both.** A service can be fast and error-free while its model is wrong,
and a model can be right inside a service that is down.

**The three OpenTelemetry signals:**
- **Traces**: one request as a tree of timed **spans**
  (`POST /predict` → `features` → `model.predict`). Answers "where did the time go
  *in this request*". The FastAPI instrumentation adds the request span and a
  latency histogram for free.
- **Metrics**: numbers aggregated over time. A **counter** only goes up
  (decisions made); a **histogram** puts values in buckets (latency, scores) so
  percentiles can be computed later.
- **Logs**: events with context. Here the prediction log does that job.

Everything **model-specific** (decisions, scores) must be added by hand: no
library knows what the model decides.

### How: what we added (`labs/lab11/app.py`, commit `777f70d`)

```python
telemetry.setup(app)                       # no-op unless OTLP endpoints are in the environment
TRACER, METER = telemetry.tracer(), telemetry.meter()
DECISIONS = METER.create_counter("claims_decisions", unit="{claim}", ...)
P_REJECT  = METER.create_histogram("claims_p_reject", unit="1",
            explicit_bucket_boundaries_advisory=[0.001, 0.005, 0.01, 0.015, 0.017,
                                                 0.02, 0.03, 0.05, 0.1, 0.2, 0.5, 1.0])
LOG = telemetry.PredictionLog()            # /predictions/<hostname>.jsonl, silently off if not writable

def decide(claims):
    with TRACER.start_as_current_span("features"):      X, rows = to_frame(claims)
    with TRACER.start_as_current_span("model.predict"): p = model.predict_proba(X)[:, 1]
    ...  per claim:
        attrs = {"decision", "language", "channel", "model_version"}
        DECISIONS.add(1, attrs); P_REJECT.record(p, attrs)
        log_rows.append({**row, claim_id, claim_date, p_reject, decision, threshold, model_version})
    LOG.write(log_rows)
```

Decisions to be able to defend:
- **Histogram buckets around the threshold 0.017.** The default buckets run
  0–10,000, which would put every score in the first bucket. Our boundaries
  0.015 / 0.017 / 0.02 let the dashboard show how many scores sit just below or
  above the decision line, which is where a drift in scores changes decisions.
- **Attributes = what we will group by** (see Cardinality below): `decision` (2)
  × `language` (2) × `channel` (4) × `model_version` (1–3) = at most **48 time
  series**. `language` is there for the fairness view; `channel` because its mix
  is expected to move.
- **The log row is the features as the model saw them**, including the
  `claims_in_last_90d` the *service* computed (not the client's), so the monitor
  sees exactly what was scored.
- `to_frame()` now returns `(X, rows)`, so the log reuses the rows already built
  (no second computation, no chance of logging something different).
- Two small things to consider: the FastAPI app still says `version="2.0"`; and the
  log row also contains `policy_id`, which the outcome join does not need
  (`claim_id` is the key). CONCEPTS: *data minimisation still applies: log what
  the model saw and what it said, plus ids to join the outcome*. Keep `policy_id`
  only if you can say why (e.g. auditing `claims_in_last_90d`).

**Cardinality.** Every distinct combination of attribute values is its own time
series. Add `claim_id` as an attribute and you create one series per claim, and
the metrics store falls over. **Per-entity data belongs in the prediction log,
not in metric attributes.** The FastAPI instrumentation's own `http_host`
(container IP) is a quieter version of the same mistake: a new series every time
a container restarts.

### A4: what observability costs (ours, `overhead.txt`, 2 rounds)
`ab.sh` runs each image alone on port 18001, telemetry on, 10 s per mode,
alternating arms. Claims per second:

| Mode | Round | v2 (`122acf0f370f`) | v3 (`claims:v3`) | change |
|---|---|---|---|---|
| 1 client | 1 | 12.2 | 14.3 | +17% |
| 1 client | 2 | 13.8 | 14.0 | +1% |
| 8 clients | 1 | 6.5 | 5.7 | −12% |
| 8 clients | 2 | 5.5 | 5.5 | 0% |
| batch 50 × 4 | 1 | 316.7 | 245.9 | **−22%** |
| batch 50 × 4 | 2 | 379.3 | 305.6 | **−19%** |

(Reference, 3 rounds: 1 client −10% to +3%; 8 clients −8% to −14%; batches −6% to −21%.)

**Reading it:**
- **Batches: a consistent −19% to −22%**, in both rounds. This is the clearest
  cost: per claim, v3 writes a JSON line and records two instruments, so the
  cost grows with claims per second, and batches push the most claims per
  second. (The reference did not measure which part costs most, and nor did we.)
- **1 and 8 clients: within noise.** +17% and +1% for the *slower* image cannot be
  a real speed-up; it shows how noisy one 10-second sample is. Two rounds are
  the minimum; the runsheet suggests three (`ab.sh … 3`).
- **A finding to explain in the report**: our 8-client throughput (5.5–6.5
  claims/s, p50 ≈ 1.3–1.7 s) is **lower** than 1-client (12–14 claims/s). More
  clients should not reduce throughput; it suggests the laptop is CPU-starved
  (WSL, one uvicorn worker, the observability stack running alongside). The
  reference got 179–194 claims/s at 8 clients. This is not explained yet.

### A5: shipping v3 (to do)
Push → pipeline → canary compares v3 with a fresh **v2 baseline**. Reference:
`PROMOTE`, canary p50 7.7 ms vs baseline 7.6 ms. Save the deploy log as
`reports/lab13/canary_v3.txt`. Then send a little load and screenshot one trace
in Jaeger (`trace.png`; reference: `features` 2.75 ms + `model.predict` 7.43 ms
of 12.8 ms).

**Why the canary cannot see the overhead the A/B saw**: at 10% of traffic,
neither the canary nor the baseline is busy, and overhead only shows **under
load**. A canary detects *gross* regressions (Lab 12's 6.6× slow image), not a
20% throughput cost. Capacity effects need a load test.

### In production
- **Instrument once with OpenTelemetry**; auto-instrumentation for HTTP, DB and
  queues, manual spans and metrics for business logic.
- **Sampling**: production traces are sampled (keep 1–10%, or **tail sampling**
  in the Collector: keep all slow or failed traces), because tracing every
  request is expensive.
- **Exemplars** link a latency-histogram bucket to an example trace, from
  "p95 is up" to "this request, and this span".
- **Prediction logging** at scale: services publish each decision to a queue
  (Kafka, Kinesis, Pub/Sub), which lands in a **warehouse table partitioned by
  day** (BigQuery, Snowflake, Delta Lake). Managed platforms do this as
  "inference/data capture" (SageMaker Data Capture, Vertex AI request-response
  logging). PII is minimised or tokenised before it is stored.
- **Cardinality budgets** are enforced (per-metric limits, attribute allow-lists
  in the Collector), because a high-cardinality label is a classic way to take a
  metrics system down.

---

## Part B · The year, live (B1–B3)

### What
- **B1**: clear the log of test traffic, then `replay.py` months 12–23 through the
  router, 15 s per month, with the dashboard open.
- **B2**: state an **SLO** for `/predict` latency and report month by month
  whether it held; if not, change the service or the objective.
- **B3**: from the dashboard alone (no outcomes), write two things that changed
  during the year.

### Why
- The replay makes a year **visible**: at 15 s per month the dashboard's time
  axis reads like a calendar.
- **An SLO you never check is decoration.** It turns "fast enough" into a number
  you can be held to.
- B3 forces the question: *what could you have known on the day, without
  outcomes?* Part D checks the list.

### How: SLOs and error budgets
- **SLI** (indicator): what you measure, e.g. p95 latency of `/predict`.
- **SLO** (objective): the promise, e.g. *95% of `/predict` requests answered
  within 50 ms, each month*.
- **Error budget**: what the promise leaves over. At 99.9% availability, 0.1% may
  fail. **While budget remains, ship; when it is spent, stop shipping features and
  fix reliability.**
- Reference: at ~135 claims/s (≈ 60% of one worker) p95 breached 50 ms in **7 of
  12** months. The service was nowhere near full, but queueing had already pushed
  the tail past the SLO. Real Aurora traffic is 2,000 claims/day ≈ **0.023
  claims/s**, so the replay is really a **load test** thousands of times real
  load. Say so in the report.

**Expect very different numbers on our laptop.** The replay sends single
`/predict` requests with 8 concurrent clients, and needs about 2,050
claims/month ÷ 15 s ≈ **135 claims/s** to keep pace. Through the router in
Lab 12 we measured **21.1 claims/s** at 8 clients (`load_during_release.txt`).
So the replay will fall behind its pacing, take on the order of 20 minutes
instead of 3, and run at saturation, which means p95 far above 50 ms in
**every** month. That is an honest result, not a failure: state the measured
throughput, the SLO, the breach per month, and the fix. Options:
1. **change the service**: a second uvicorn worker (Stretch 1; costs memory), or
   more replicas behind the router;
2. **change the promise**: an SLO set at real Aurora load, with the replay
   reported as a load test.

**B3, what the dashboard can show without outcomes** (reference findings, to
check against ours): the **channel mix** moving towards the app, and the
**automation rate by language** being very different from the first day.
Neither says anything about whether the model is *right*.

### In production
- SLOs follow the **Google SRE** model: SLIs from the user's side (the load
  balancer, not the app), SLOs per month or per 28 days, an **error-budget
  policy** agreed with product.
- **Burn-rate alerts** (multi-window, multi-burn-rate) page when the budget is
  being spent too fast, e.g. 2% of a month's budget in one hour, instead of
  alerting on every spike.
- **Load testing and capacity planning** (k6, Locust, Gatling) before launch;
  autoscaling (Kubernetes HPA on CPU or request rate) so the tail does not grow
  with traffic.
- Replaying recorded production traffic against a new version ("traffic
  replay", e.g. GoReplay) is a real technique for testing capacity and
  behaviour.

---

## Part C · Three monitors (C1–C6)

### What
Implement four functions in `labs/lab13/monitor.py` (each 10–20 lines, each with
a test in `test_monitors.py`), set the five bounds in `monitor_gate.yaml`, then
`monitor.py fetch` and `monitor.py history`.

### Why: three kinds of drift, three detectors

| Drift | What changes | Detector | Needs outcomes? |
|---|---|---|---|
| **Data** (covariate) | the inputs, P(x) | PSI per feature, this month vs training | no |
| **Prediction** | the scores, P(ŷ) | PSI on the score | no |
| **Concept** | the relationship, P(y \| x) | cost and calibration against outcomes | **yes** |

Input monitors are cheap and early but see only inputs. A change in **what the
inputs mean** (a rule change, a new fraud pattern, a policy that now pays what it
used to refuse) leaves the inputs exactly as they were. Only outcomes can show
it.

**Build the monitors before looking at the answers**: a monitor tuned after you
have seen the drift is a monitor that knew where to look.

### How: label delay, "as of"
Outcomes arrive **one month late**. A report **as of month M** uses inputs up to
month M and **outcomes up to month M − 1**. A concept drift that starts in
month 14 can be seen **at the earliest in month 15**: the label delay sets a
floor on detection time. Every time you write "the monitor saw X in month N",
check which month's outcomes it had.

What `report(as_of)` (provided) does with your functions:
1. **input drift**: `psi(training, this month)` for every feature + `p_reject`;
   alert if any > `psi_max`;
2. **performance** on the labelled month (`as_of − 1`): `business()`, a **3-month
   rolling cost** (alert if > `cost_3m_max_inr`), and `calibration_slices()`
   compared with each slice's own level in months 12–13 (alert if it moved more
   than `slice_z_change_max`);
3. **subgroups**: automation ratio this month (no labels needed), AUC gap on the
   labelled month.

### How: C1, `psi(reference, current)`
```
PSI = Σ over bins (a − e) · ln(a / e)     e = reference share, a = current share
```
- **Categorical / boolean**: one bin per value, over the **union** of values seen
  in either (a brand-new category must count, not crash).
- **Numeric**: `bins` quantile edges of the **reference** (`np.quantile`), current
  values **clipped** into the reference range (so a new extreme lands in the
  end bin).
- **Floor every share at 1e-4**, so an empty bin cannot divide by zero or give
  `ln(0)`.
- Tests: PSI = 0 for identical data; > 0.25 for a 1-σ shift; finite with a new
  category.
- Rule of thumb: < 0.1 stable, 0.1–0.25 watch, > 0.25 act. That rule comes from
  **credit scorecards**, not from our features. Reference: **channel** went 0.10 →
  **0.76** as customers moved to the app, and the reject rate was the same in
  every channel (0.125–0.136 in months 18–23). **Diagnosis**, where the real
  change lived, stayed ≤ 0.02. *The loudest input alert was the least important.*

### How: C2, `calibration_slices(month)`
For each slice column and each value with **≥ 30** claims:
```
n = claims,  observed = Σ y,  expected = Σ p_reject,  z = (observed − expected) / √(Σ p(1 − p))
```
Indexed `"column=value"` (e.g. `diagnosis_group=cataract`).
- A calibrated score means what it says: of claims scored 0.3, ~30% are rejected.
- **z < 0**: fewer rejections than the model predicted (it **over-predicts** risk
  for that slice); **z > 0**: more.
- |z| above ~3–4 on a slice of hundreds is more than chance.
- **Overall calibration can hide a slice.** Reference: across all claims, z ≈ 0–1
  after month 14; in one diagnosis group, z went from −0.2 to **−5.8** that month.
- **Alert on change, not level.** Some slices are off from the first day
  (reference: new policies, z +6 to +14 in **every** month). An alert on level
  fires every month and teaches the team to ignore it, which is why `report()`
  compares with the slice's own months 12–13 level.

### How: C3, `business(month)`
Lab 8's cost on one month: `cost_per_claim = (₹500 × reviews + Σ claim_amount of
bad claims auto-approved) / n`, plus `automation_rate`, `bad_claims_paid`, and
`auc = roc_auc_score(y, p_reject)`. The test checks a four-claim example by hand.
**One month is noise**: one wrongly paid claim moves a month by ~₹50 a claim,
which is why the gate uses the **3-month average**.

### How: C4, `subgroups(month, labelled)`
- Always (no labels): `automation_en`, `automation_hi_en`,
  `automation_ratio = hi-en / en`.
- Only when labelled: `auc_gap = AUC(en) − AUC(hi-en)`.
- **The four-fifths rule** (from US employment law): a group receiving a benefit
  at < 80% of another group's rate should be investigated. It is a **screen, not
  a verdict**, and it needs **no outcomes**, so it can run on day one.
- Reference: at the deployed threshold recall ≈ 0.99 for **both** languages (the
  model misses almost nothing, because almost everything is reviewed). The gap
  moves to **who is fast-tracked**: English ~7.5% auto-approved, Hinglish ~3–4%,
  ratio **0.34–0.66** in every month. 66% of Hinglish claims are coded `other`.

### How: C5, the gate (`monitor_gate.yaml`): to decide, each with a source
The lab gives no answers here; these are **starting points with their sources**,
to be confirmed or changed by the team:

| Bound | Candidate | Source / argument |
|---|---|---|
| `psi_max` | 0.25 | rule of thumb "act"; decide whether a harmless channel shift should page anyone (it will cross it) |
| `cost_3m_max_inr` | 500 | reviewing everything costs ₹500 (Lab 8/11); above it, the model loses to no model |
| `slice_z_change_max` | ~4 | CONCEPTS: \|z\| 3–4 is beyond chance; a *difference* of two z's is noisier (≈ √2 ×), so a bit above 3 |
| `automation_ratio_min` | 0.8 | the four-fifths rule |
| `auc_gap_max` | measure months 12–13 first | no external standard; set from the observed gap + headroom, and say so |

`monitor.py` refuses to run while any bound is `null`.

### C6: the history (reference, to compare ours with)
24,619 decisions; first fired: **subgroup month 12 · performance month 15 ·
input drift month 16**. With different bounds our months may differ: explain why.

### In production
- **Monitoring platforms**: Evidently, WhyLabs, Arize, Fiddler, NannyML; managed:
  SageMaker Model Monitor, Vertex AI Model Monitoring, Azure ML. All compute
  per-feature drift (PSI, KS, Jensen–Shannon), prediction drift, and
  performance when labels arrive.
- **Label delay is everywhere**: fraud chargebacks arrive in 30–90 days, loan
  defaults in months or years, and some outcomes never arrive (auto-approved
  claims nobody audits). Industry responses:
  - **audit samples** (review a random % of auto-approvals: Stretch 3);
  - **proxy labels** (early signals that correlate with the outcome);
  - **performance estimation without labels** (e.g. NannyML's confidence-based
    estimation);
  - and **prediction drift** as an early, label-free warning.
- **Fairness monitoring**: disparate-impact ratio (the four-fifths rule),
  equal-opportunity gaps; libraries Fairlearn, AIF360. Fairness checks belong
  **in the pre-release gate too** (Lab 12's gate never asked), not only in
  production monitoring.

---

## Part D · The gate and the decision (D1–D3)

### What
- **D1**: for each monitor, the report of the month it first fired
  (`monitor.py report --as-of N > asof_N.json`); classify every alert as
  **drift**, **standing** or **false alarm**, with evidence.
- **D2**: the month-14 change: which claims, what happened, how the monitor found
  them, why the input monitor could not.
- **D3**: a one-page note to the head of claims: what happened and since when,
  cost per claim and per year, what to do today and next, what we do not know.

### Why: an alert is a claim

| | Meaning | Response |
|---|---|---|
| **Drift** | something changed, recently | investigate, mitigate, fix the cause |
| **Standing** | always true, newly noticed | a known issue with an **owner and a date**, not a page every month |
| **False alarm** | nothing is wrong | the monitor needs a better bound or statistic |

**A monitor that pages for all three will soon be ignored.** In the reference,
the three alerts fall one in each class:
- **subgroup (month 12)**: **standing**: the ratio was 0.34–0.66 from the first
  day; nothing changed;
- **input drift on channel (month 16)**: **false alarm** for the model: PSI 0.76,
  but the reject rate is the same in every channel;
- **performance / calibration (month 15)**: **drift**: the real change.

### How: D2, the month-14 change
Found **without being told where to look**: `calibration_slices()` scans every
slice, and `report()` lists those whose z moved most. Reference, as of month 15:
**tenure 12–24 months −8.8 z**, hernia −6.3, kidney stone −6.2, cataract −4.9,
knee replacement −4.5.

- All negative: **far fewer of these claims are rejected than the model
  predicts**. Something now *pays* what used to be refused.
- A hypothesis to test in the data, **not established**: these diagnoses are
  typical "specified-illness waiting period" procedures in Indian health
  insurance, and the tenure band is 12–24 months. The pattern is consistent with
  a **shortened waiting period** (claims in months 12–24 of a policy that used to
  be rejected are now paid). Check it: reject rate by diagnosis × tenure band,
  before and after month 14.
- **Why no input monitor could find it**: the same diagnoses and tenures keep
  arriving in the same proportions (reference: diagnosis PSI ≤ 0.02). P(x) is
  unchanged; only P(y | x) changed. Only outcomes show that.
- **Why the overall number hid it**: overall calibration stayed at z ≈ 0–1; the
  change is concentrated in a few slices.

### How: D3, the decision in rupees
Reference measurements: months 14–23 cost **≈ ₹575 a claim** vs **₹500** for
reviewing everything, ≈ **₹5.5 crore a year** at 2,000 claims/day.
Retraining (months 0–15 and 4–15; thresholds chosen on 16–17; tested on 18–23)
improved AUC 0.886 → 0.906 and **still did not beat ₹500**.

The note's structure (one page, for a claims manager, every number measured):
1. **What happened, since when**: in plain words, with the first month we could
   have known (month 15, because outcomes are a month late).
2. **What it costs**: ₹/claim and ₹/year vs reviewing everything.
3. **What to do today**: **mitigate first**. The **kill switch** routes every
   claim to review, which is what the business did before the model. It needs
   no retraining, ships through the pipeline in minutes, and has a known cost
   (₹500/claim) (Stretch 2).
4. **What to do next**: understand the rule change with the claims team; decide
   about retraining only against the ₹500 bar; give the language gap an
   owner and a date.
5. **What we do not know**: e.g. outcomes of auto-approved claims nobody audited;
   whether the rule change is complete.

Write it **blameless**: describe what the system allowed to happen (no
monitor on outcomes, no fairness bound in the release gate), not who failed.

### In production
- **Incident management**: severity levels, an incident commander, a runbook,
  and the rule **mitigate first, diagnose second**.
- **Fallbacks / kill switches**: ML systems keep a safe default (rules engine,
  human review, a previous model) behind a feature flag, so switching off the
  model is a config change, not a deployment.
- **Blameless postmortems** (Google SRE, Etsy): timeline, impact, contributing
  factors, action items with owners, written about the system, not the person.
- **Retraining policy**: scheduled (monthly) or triggered (by a monitor), always
  as **champion vs challenger** on recent held-out data, and promoted only if it
  beats the champion *and* the no-model baseline: exactly the bar the reference
  retrain failed.
- **Model risk management** (common in banking and insurance): models have
  owners, documented limitations, periodic validation, and a defined process to
  suspend them.

---

## Stretch (optional)

1. **Fix the SLO**: two uvicorn workers, replay again, report the SLO per month and
   the memory cost.
2. **The kill switch**: "review everything" as a release through the pipeline, in
   minutes, without retraining. Decide what should turn it on (e.g. the 3-month
   cost alert).
3. **Audit sampling**: `business()` on a 10% audit sample of auto-approvals. How
   many months until the cost alert fires? (Fewer labels means more noise,
   and so later detection.)
4. **An alert that pages**: one monitor as a Grafana alert rule. The candidate
   that deserves to wake someone is the **3-month cost** (real money, drift);
   not the channel PSI (false alarm) and not the language ratio (standing:
   a ticket, not a page).

---

## Deliverables checklist (with our status)

| Deliverable | Status |
|---|---|
| `pyproject.toml`, `uv.lock` (OTel pinned) | ✅ |
| `labs/lab11/app.py`, `telemetry.py`, `Dockerfile`, `Dockerfile.dockerignore` | ✅ (commit `777f70d`) |
| `overhead.txt` | ✅ 2 rounds (a 3rd would strengthen the 1- and 8-client rows) |
| `canary_v3.txt`, `trace.png` | ❌ |
| `replay.txt`, `dashboard.png`, `slo.md` | ❌ Part B |
| `monitor.py` (4 functions), `test_monitors.py` 6/6, `monitor_gate.yaml` | ❌ Part C |
| `history.txt`, `asof_<month>.json` for each first alert | ❌ Part C/D |
| `agent_log.md`, `report.md` (incl. the D3 note), `CONTRIBUTIONS.md` | ❌ |
| tag `lab13`; `observe.py down` at the end | ❌ |

---

## The thread through all four parts

| Part | The lesson | The industry name |
|---|---|---|
| A | telemetry for the service, a prediction log for the model; both cost something, measured | observability, OpenTelemetry, inference logging, cardinality |
| B | an SLO is a checked promise; a replay is a load test | SRE, SLO / error budget, capacity planning |
| C | three drifts, three detectors; outcomes arrive late; alert on change | model monitoring, PSI, calibration, label delay, fairness screens |
| D | every alert is drift, standing or false; mitigate first; decide in rupees | incident response, kill switch, blameless postmortem, champion/challenger |

> **A dashboard tells you the service is up. Only outcomes tell you the model is
> right, and they come late. Build the monitor that can wait for them.**
