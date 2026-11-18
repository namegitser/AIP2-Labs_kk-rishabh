# Lab 13 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| Telemetry vs the prediction log | Part A | T7 §3 |
| OpenTelemetry: traces, metrics, logs | Part A | T7 §3 |
| Cardinality | Part A | T7 §3 |
| What observability costs | Part A | T7 §3 |
| SLOs and error budgets | Part B | T7 §4 |
| Three kinds of drift, three detectors | Part C | T7 §5 |
| Label delay: "as of" | Part C | T7 §5 |
| PSI | Part C | T7 §5 |
| Calibration by slice | Part C | T7 §5 |
| Aggregates hide subgroups; the four-fifths rule | Part C | T7 §6 |
| Drift, standing, false alarm | Part D | T7 §7 |
| Mitigate first; the kill switch | Part D | T7 §7 |

---

## Telemetry vs the prediction log

| | Telemetry | Prediction log |
|---|---|---|
| Question | is the **service** healthy right now? | is the **model** still right? |
| Grain | aggregated: counts, rates, histograms | one line per decision: inputs, score, decision, version |
| Age | seconds | read weeks later, when outcomes arrive |
| Reader | a dashboard, an alert, the person on call | a batch job (`monitor.py`) |
| Store here | Prometheus (metrics), Jaeger (traces) | JSON lines on a volume |
| In industry | the same tools | a warehouse table, partitioned by day |

You need both. A service can be fast and error-free while its model is wrong,
and a model can be right inside a service that is down.

**Data minimisation still applies** (Lab 10): log what the model saw and what
it said, and ids to join the outcome. Nothing else from the request.

---

## OpenTelemetry: traces, metrics, logs

One open standard, and one SDK per language, for three signals:

- **Traces**: one request, as a tree of timed **spans**
  (`POST /predict` → `features` → `model.predict`). They answer "where did the
  time go *in this request*".
- **Metrics**: numbers aggregated over time. A **counter** only goes up
  (decisions made). A **histogram** buckets values (latency, scores) so you
  can ask for percentiles later.
- **Logs**: events with context. (Here the prediction log does that job,
  outside OpenTelemetry.)

The service *pushes* over OTLP. Here, metrics go straight into Prometheus and
traces into Jaeger. Services, not the backends, are instrumented once, and the
backends can change. The FastAPI instrumentation adds a span and a latency
histogram per request for free. Everything model-specific (decisions, scores)
you add yourself, because no library knows what your model decides.

---

## Cardinality

Every distinct combination of attribute values is its own time series.
`decision` (2) × `language` (2) × `channel` (4) × `model_version` (1–3) is at
most 48 series: fine. Add `claim_id` and it is one series per claim, and the
metrics store falls over. **Attributes are for things you will group by**, and
anything per-entity belongs in the prediction log. The instrumentation's own
`http_host` attribute (the container's IP) is a quieter version of the same
mistake.

---

## What observability costs

Measured, v2 against v3, back to back, three rounds (each round's change):

| | v2 | v3 (telemetry + prediction log) | change |
|---|---|---|---|
| 1 client | 191–201 claims/s | 181–197 | −10% to +3%: within noise |
| 8 clients | 179–194 | 155–176 | −8% to −14% |
| batch 50 × 4 | 7,161–7,974 | 6,106–6,703 | −6% to −21% |

The cost grows with the claims per second, which points at the per-claim work
(a JSON line and two instruments per claim); the reference did not measure
which part. One round could not have told you any of this. The canary did
not see it (p50 7.7 vs 7.6 ms), because at 10% of traffic neither pool was
busy. Overheads show under load, and the A/B is where you measure them.

---

## SLOs and error budgets

A **service level objective** is a number you promise about the service as its
users experience it: *95% of `/predict` requests answered within 50 ms, each
month*. An **error budget** is what the promise leaves over: at 99.9%
availability, 0.1% of requests may fail. While budget remains, you ship. When
it runs out, you stop shipping features and fix reliability.

Measured today: at about 135 claims/s (roughly 60% of one worker's capacity)
the p95 breached 50 ms in **7 of 12** months. The service was nowhere near
full, but the queueing had already pushed it past the SLO. The fix is a
second worker, or a different promise. An SLO you never check is decoration.

---

## Three kinds of drift, three detectors

| Drift | What changes | Detector | Needs outcomes? |
|---|---|---|---|
| **Data** (covariate) drift | the inputs: P(x) | PSI or KS per feature, this period vs training | no |
| **Prediction** drift | the scores: P(ŷ) | PSI on the score | no |
| **Concept** drift | the relationship: P(y \| x) | performance and calibration against outcomes | **yes** |

The input monitors are cheap and early and see only the inputs. A change in
*what the inputs mean* (a rule change, a new fraud pattern, a policy that now
pays what it used to refuse) leaves the inputs as they were. Only outcomes can
show it.

---

## Label delay: "as of"

Outcomes arrive late: a review takes weeks, an audit months, and some never
come. Here outcomes arrive **one month** late, so a report **as of month M**
has inputs to month M and outcomes to month M − 1. A concept drift in month 14
can be seen **at the earliest in month 15**. The reference monitor saw it
exactly then. Detection time has a floor, and the label delay sets it.

---

## PSI

The Population Stability Index compares a distribution with a reference:

    PSI = Σ over bins (a − e) · ln(a / e)       e, a = share of reference, current in each bin

Categorical: one bin per value. Numeric: deciles of the reference. The rule of
thumb says < 0.1 stable, 0.1–0.25 watch, > 0.25 act. That rule was set for
credit scorecards, not for your features. Measured here: **channel** went 0.10
→ **0.76** as customers moved to the app, and the reject rate was the same in
every channel. **Diagnosis**, where the rule change lived, stayed ≤ 0.02. The
loudest input alert was the least important one.

---

## Calibration by slice

A calibrated score means what it says: of claims scored 0.3, about 30% are
rejected. Check it per slice:

    expected = Σ p        observed = Σ y        z = (observed − expected) / √(Σ p(1 − p))

|z| above about 3–4 on a slice of hundreds is more than chance. Two lessons
from the reference:

- **Overall calibration can hide a slice.** Across all claims, observed vs
  expected was fine after month 14 (z ≈ 0–1). In one diagnosis group, z went
  from −0.2 to **−5.8** in that same month.
- **Alert on change, not level.** Some slices were off from the first day
  (new policies: z of +6 to +14 in every month). An alert on level fires every
  month and gets ignored. Compare each slice with its own level in the first
  production months.

---

## Aggregates hide subgroups; the four-fifths rule

At the deployed threshold almost every claim is reviewed, so the model misses
almost nothing, in either language: recall ≈ 0.99 for both. The gap moves
somewhere else, to **who is fast-tracked**. English claims were auto-approved
about 7.5% of the time, Hinglish about 3–4%. Same model, same threshold,
different service.

The **four-fifths rule** comes from US employment law. It says a group that
receives a benefit at less than 80% of another group's rate should be
investigated. It is a screen, not a verdict, and it needs **no outcomes**: you
can compute it from the prediction log or the dashboard on day one. Here the
ratio was 0.34–0.66 in every month. That is not drift. The model shipped this
way (66% of Hinglish claims are coded `other`), and Lab 12's gate never asked.

---

## Drift, standing, false alarm

Every alert is one of:

| | Meaning | Response |
|---|---|---|
| **Drift** | something changed, recently | investigate; mitigate; fix the cause |
| **Standing** | always true, newly noticed | a known issue with an owner and a date, not a page every month |
| **False alarm** | nothing is wrong | the monitor needs a better bound or a better statistic |

A monitor that pages for all three will soon be ignored.

---

## Mitigate first; the kill switch

When production is losing money, the first job is to **stop the loss**, and the
second is to find out why. For a triage model the mitigation is usually a
**kill switch**: route every claim to review, which is exactly what the
business did before the model existed. It needs no retraining, can be released
in minutes, and costs a known amount (₹500 a claim here).

Measured in the reference: months 14–23 cost about **₹575 a claim** against ₹500
for reviewing everything, around **₹5.5 crore a year** at 2,000 claims a day.
Retraining on more recent data improved AUC from 0.886 to 0.906 and still did
not beat ₹500. Then the **blameless** part: the note describes what the system
allowed to happen, not who failed, because the next person in that seat will
make the same choices unless the system changes.
