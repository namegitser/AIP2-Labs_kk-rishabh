# T7 — Delivery and Operations
**AI in Practice 2 · Theory 7 · 90 minutes · Week 3**

> **Prepares you for:** Lab 12 (ship it continuously) and Lab 13 (operate it)
> **Assumes:** Labs 8–11. Your model rebuilds bit for bit, your service has a
> contract, and training and serving share one definition. Today's question is
> what happens after the first release, and after the hundredth.

---

## Running order

| Min | Segment |
|---|---|
| 0–15 | §1 CI/CD for ML: the pipeline builds the model, and the eval gate |
| 15–35 | §2 Releasing: blue/green, canary, shadow, and rollback as a drill |
| 35–47 | §3 Observability: telemetry, traces, and the prediction log |
| 47–55 | §4 SLOs and error budgets |
| 55–72 | §5 Drift: three kinds, three detectors, and the label delay |
| 72–80 | §6 Aggregates hide subgroups |
| 80–87 | §7 Incidents: mitigate first, then the blameless note |
| 87–90 | Labs 12–13 briefing |

Every number in this lecture comes from this course's claims service, run
through a real GitHub Actions pipeline and a replay of its year in production.
The runs are in the reference record.

---

## 1. CI/CD for ML

### 1.1 What each removes

**Continuous integration** runs every check on every change, the same way,
without anybody choosing to. It removes *remembering*: every failure in Labs
8–11 was caught because somebody ran a check. **Continuous delivery** keeps
every green change releasable and makes releases small and reversible. It
removes *courage*. The two failures they prevent are a check nobody ran and a
release nobody dared undo.

### 1.2 The pipeline, and where it runs

```
push ─► lint ─► reproduce ─► test ─► eval-gate ─► image ─► deploy (canary)
          13 s      25 s       16 s      13 s        17 s      19 s        (reference)
```

GitHub Actions separates the **orchestrator** (GitHub: which job, when, the
logs) from the **runner** (the machine that does the work). The course runs
the runner on one team laptop, inside the course container:

- the claims data never leaves the laptop, a small rehearsal of the NDA
  conversations in T10;
- CI's environment *is* the development environment, so there is no second
  environment to drift;
- "deploy" can reach the laptop's Docker.

The price: a self-hosted runner executes whatever the workflow says, with the
container's Docker access. **Private repositories only.** On a public one, a
pull request from a stranger is a program running on your laptop.

Measured push → verdict: **1 m 59 s** at best; **4 m 30 s** when GitHub waited
about a minute before dispatching each job. Same workflow, same runner. Some of
your pipeline's latency is not yours.

### 1.3 CI builds the model

A model file is a claim. A build is evidence. CI never deploys an artefact
somebody uploaded. It pulls the raw data, rebuilds everything, and checks that
the result is the model the commit says it is (the prediction fingerprint from
Lab 8), before anything else runs. Lab 8's clean clone becomes a check on every
push.

This was not the first design. The first pulled the committed artefacts from
DVC, and it passed every run on the reference laptop. Writing the handout
exposed its flaw: each laptop's DVC store is local, the runner sees only one of
them, and a model a teammate built was invisible to CI. Rebuilding makes the
question irrelevant. Measured: parameters changed and committed without
`dvc repro` → red in **49 s**, with the two fingerprints side by side.

### 1.4 The evaluation gate

Tests say the code does what it says. An **evaluation gate** says the model is
still worth deploying. It asks three questions:

| Question | Bound | Reference |
|---|---|---|
| Still good at its job? | floor on AUC | ≥ 0.905 (the skewed model as served scored 0.9025) |
| Still worth having? | ceiling on ₹/claim at the **no-model** cost | ≤ ₹500 (review everything) |
| Suspiciously good? | ceiling on AUC | ≤ 0.95 (the leak scored 0.997) |

A bound comes from a measurement, with about a standard error of headroom (the
same rule as Module 1's Lab 7). Write the source beside it.

**Measured, the case for more than one bound.** `learning_rate: 0.5` passed
every test. Its AUC fell to 0.891, and its cost per claim fell too, to **₹492**
against the honest model's ₹498. A cost chosen and scored on the same 3,796
holdout claims is noisy enough to reward a worse ranker. A cost-only gate would
have shipped it; the AUC floor caught it.

**And the uncomfortable one.** The honest model passes the cost bound by ₹2.
That is Lab 11's finding (the saving is within noise) showing up in CI. §5 shows
what production made of it.

### 1.5 Immutable images

Tag an image with the commit that built it and never reuse the tag. `latest`
names a different build tomorrow, so it can be neither audited nor rolled back
to. The deploy step pulls what CI pushed and never rebuilds.

---

## 2. Releasing

### 2.1 Four strategies

| Strategy | Mechanism | Catches | Cost |
|---|---|---|---|
| Recreate | stop old, start new | "does it start", after users notice | downtime |
| Blue/green | two environments, switch everything at once | "does it start", before users do | 2× capacity; if wrong, wrong for everyone |
| **Canary** | a small share of real traffic, judged, then all or nothing | runtime regressions on real inputs | a few users see a bad version, briefly |
| **Shadow** | every request also to the new version; its answer discarded | decision differences, request by request, at zero user risk | 2× compute; side effects must be off |

### 2.2 Judge the canary against a baseline

The obvious comparison is canary against stable, and it is wrong. Measured,
with 10% canary, 10% baseline and 80% stable, all the **same image**:

| 12 runs | canary / stable p95 | canary / baseline p95 |
|---|---|---|
| identical image | 0.37–0.89 | 0.60–2.31 (median 0.99) |
| image without `OMP_NUM_THREADS=1` | 1.46–2.23 | 2.30–5.26 (median 3.43) |
| rule `> 2× + 5 ms` fires | **1 / 12** on the slow image | **11 / 12** on the slow image, **0 / 12** on the identical one |

Stable carries eight times the traffic and queues more, so a canary compared
with it looks fast. The fix (Netflix's Kayenta popularised it) is a
**baseline**: the old version, started fresh, given the same share. Compare
like with like: same load, same age, same warm-up.

### 2.3 Noise before rules

A threshold is a decision about noise, so measure the noise first. Run a
canary with *nothing* different, several times, and tabulate. A rule inside
that spread rolls back good releases. The slow image in 2.2 passed every test
and the whole of CI. Only the running system could show it.

### 2.4 Fidelity: served = evaluated

A canary can also check that the new version answers **exactly** as the model
CI evaluated. Re-score every claim it served, in-process, with the same code,
bundle and data. Any difference is the image, the environment or the data.
Measured: a production history volume two weeks stale → 3 of 42 canary scores
differ (max |Δp| 0.10) → refused. It is Lab 11's skew, checked on the live
system. On 40 claims the automation rate of identical pools swung from 2% to
19%: rates are weak evidence at canary sizes, and exact re-scoring is strong.

### 2.5 Rollback is a drill

| Way back | Measured | Leaves `main` |
|---|---|---|
| Rollback: restart the stopped previous version, switch | **6.3–6.7 s** | still holding the bad change |
| Revert through CI | **2 m 10 s** – ~5 min | correct |

Keep the previous version stopped, not deleted, so that a rollback costs a
container start and not a rebuild. Reach for the rollback first, and revert
right after, or the next push ships the bad change again.

**Zero downtime is not zero dropped.** Across two releases and two rollbacks
under load, **1 of 15,892** requests failed. A connection kept alive through a
router reload was closed under the client. It is not in the router's log,
because the router never received it. Clients retry requests that are safe to
repeat.

---

## 3. Observability

### 3.1 Two questions, two records

| | Telemetry | Prediction log |
|---|---|---|
| Asks | is the **service** healthy now? | is the **model** still right? |
| Grain | aggregates: rates, histograms | one line per decision |
| Read | in seconds, by a dashboard or alert | weeks later, with outcomes, by a batch job |

A service can be fast and error-free while its model is wrong. Only the
prediction log, joined with outcomes, shows the second.

### 3.2 OpenTelemetry

One vendor-neutral standard for three signals: **traces** (a request as a tree
of timed spans), **metrics** (counters, histograms), **logs**. You instrument
once, push over OTLP, and choose the backends later. The course uses Prometheus
for metrics and Jaeger for traces, with Grafana over both. One traced request
under load: 12.8 ms, of which `features` 2.75 ms and `model.predict` 7.43 ms.
Libraries instrument HTTP for free. What the *model* decides, you instrument
yourself.

**Cardinality.** Each combination of attribute values is its own time series.
`decision × language × channel × version` is at most 48 series. `claim_id`
would be one per claim. Group-by attributes go on metrics; per-entity detail
goes in the log.

### 3.3 It is not free

v2 against v3 (telemetry + prediction log), back to back, three rounds: 1
client within noise (−10% to +3%), 8 clients **−8% to −14%**, batches of 50
**−6% to −21%**. The cost grows with the claims per second: per-claim work.
One round would have said nothing reliable. The canary did not see it (p50 7.7 vs 7.6 ms), because at 10% of the
traffic nothing was busy. Overheads appear under load, so measure them with an
A/B.

---

## 4. SLOs and error budgets

A **service level objective** is a promise about what users experience:
*95% of `/predict` within 50 ms, per month*. The **error budget** is what the
promise leaves: at 99.9% availability, 1 request in 1,000 may fail. While budget
remains, ship. When it is spent, stop shipping features and fix reliability.
The budget turns an argument between speed and safety into arithmetic.

Measured in the replay: at about 135 claims/s, roughly 60% of one worker's
capacity, p95 breached 50 ms in **7 of 12** months. Queueing breaches a latency
SLO long before throughput runs out. Either add capacity or change the promise,
and decide which with numbers.

---

## 5. Drift

### 5.1 Three things, three detectors

| Drift | What changes | Detector | Needs outcomes? |
|---|---|---|---|
| Data (covariate) | P(x) | PSI / KS per feature | no |
| Prediction | P(ŷ) | PSI on the score | no |
| **Concept** | P(y \| x) | performance, calibration, against outcomes | **yes** |

**Label drift** (P(y) moves) shows up in the outcomes too. The cheap
detectors are early and blind to concept drift, because a change in *what an
input means* leaves the input as it was.

### 5.2 The label delay sets the floor

Outcomes arrive late: weeks for a review, months for an audit, never for a
claim nobody checks. With a one-month delay, a report **as of month M** has
outcomes to M − 1, and a concept drift in month 14 cannot be seen before month
15. No monitor beats that floor, so design for it.

### 5.3 What the year showed

The model was trained on months 0–11 and replayed over 12–23. Two things
changed:

- **Channel** (customers moved to the app): PSI 0.10 → **0.76**. The reject
  rate was the same in every channel. It was harmless.
- **A rule change in month 14**: specified illnesses at 12–24 months' tenure
  went from 91.5% rejected to 5.5%. Their inputs did not change: diagnosis PSI
  ≤ 0.02, and the score's own PSI ≤ 0.023.

| Monitor | First fired | On what |
|---|---|---|
| Input drift (PSI > 0.25) | month **16** | channel: the harmless one |
| Performance (calibration by slice, 3-month cost) | month **15**, the first month with month-14 outcomes | tenure 12–24 −8.8 z; hernia −6.3; kidney stone −6.2; cataract −4.9; knee replacement −4.5 |

The loudest alert was the least important, and came a month after the quiet,
correct one.

### 5.4 Calibration by slice, and alerting on change

Expected rejections per slice = Σ p. Observed = Σ y. z = (obs − exp) / √Σ p(1 − p).
Two measured lessons:

- **Overall calibration hid it.** Across all claims, observed vs expected was
  fine after month 14 (z ≈ 0–1). The drift offset an older error.
- **Some slices are off from day one.** New policies (tenure 0–12): z of +6 to
  +14 in every month. A level alert fires forever and trains people to ignore
  it. Alert on the **change** from each slice's own level in the first
  production months.

### 5.5 What it cost, at the deployed threshold

At threshold 0.017 the model reviews about 93% of claims. Months 14–23 cost
about **₹575 a claim** against ₹500 for reviewing everything: roughly **₹5.5
crore a year** worse than no model, at 2,000 claims a day. One wrongly paid
claim moves a month by about ₹50 a claim, so judge on three months.
Retraining (months 0–15, threshold chosen on 16–17, tested on 18–23) raised AUC
from 0.886 to 0.906 **and did not beat ₹500**. Better ranking and no saving: at
₹500 a review, the automation this model can do safely is worth less than the
claims it lets through.

---

## 6. Aggregates hide subgroups

At the deployed threshold almost everything is reviewed, so recall is about
0.99 for both English and Hinglish claims. By that measure there is no gap. The
gap has moved to **who is fast-tracked**: English claims auto-approved 7.4–7.7%
of the time, Hinglish 3.1–3.5%, a ratio of **0.42–0.49** in the holdout and
0.34–0.66 month by month in production. The cause is upstream: 66% of Hinglish
claims are coded `other`, against 15.5% of English ones.

The **four-fifths rule** (US employment guidelines, 1978) flags any group
receiving a benefit at under 80% of another group's rate. It is a screen, not a
verdict, and it needs **no outcomes**, so it can run on the dashboard from day
one. This one fired in month 12 and never stopped. That is not drift. The model
shipped this way, and the Lab 12 gate never asked. A fairness bound belongs in
the **release** gate, not only in production monitoring.

---

## 7. Incidents

**Mitigate first, diagnose second.** When production is losing money or harming
people, the first job is to stop it. For a triage model the mitigation is a
**kill switch**: review everything, which is what the business did before the
model existed. It needs no retraining, releases in minutes through the same
pipeline, and costs a known amount.

**Classify every alert** as drift (something changed), standing (always true,
newly noticed: give it an owner and a date) or false alarm (fix the monitor).
A monitor that pages for all three is soon ignored.

**The blameless note.** What happened, since when, the impact in the
business's units, what was done, and what the system will do differently. It
describes what the system allowed, not who erred, because the next person in
that seat will make the same choices unless the system changes. (Google SRE,
*Postmortem Culture*.)

---

## 8. Labs 12–13 briefing

- **Lab 12 — Ship it continuously.** The runner on your production laptop; the
  pipeline; your eval gate; four red builds from four stages; the canary judged
  against a baseline, and a slow image caught that CI passed; rollback vs
  revert, timed.
- **Lab 13 — Operate it.** The service instrumented and shipped through Lab
  12's pipeline; the year replayed live; three monitors and a gate; every alert
  classified; a one-page note to the head of claims, in rupees.

---

## Reading

- Sculley et al. (2015), *Hidden Technical Debt in Machine Learning Systems*,
  NeurIPS. The paper this lecture is an answer to.
- Breck et al. (2017), *The ML Test Score: A Rubric for ML Production Readiness*.
  Score your Lab 12 pipeline against it.
- Beyer et al., *Site Reliability Engineering* (Google, 2016): ch. 4 *Service
  Level Objectives*, ch. 15 *Postmortem Culture*. Free online.
- Netflix Technology Blog (2018), *Automated Canary Analysis at Netflix with
  Kayenta*. Where the baseline comes from.
- Rabanser, Günnemann & Lipton (2019), *Failing Loudly: An Empirical Study of
  Methods for Detecting Dataset Shift*, NeurIPS.
- The OpenTelemetry documentation: *Concepts → Signals*.

## Check yourself

1. Your CI deploys the model file a teammate pushed to DVC. Name two ways that
   goes wrong, and what the pipeline should do instead.
2. A gate bounds only cost per claim. Describe a change that passes it and
   should not have shipped. What second bound catches it?
3. An identical canary shows p95 13 ms against stable's 28 ms. Why? What do
   you compare it with instead, and why does that matter for a slow release?
4. The rollback took 7 seconds and the revert 2 minutes. Which do you do
   first, and why must you do both?
5. The input-drift monitor fires on `channel` in month 16. The performance
   monitor fired in month 15. Which do you act on, and how do you decide the
   other is harmless?
6. Why could no monitor have seen the month-14 change before month 15? What
   would change if outcomes took six months to arrive?
7. Recall is 0.99 for both languages, yet the four-fifths screen fails. Explain
   both facts at once. Should the release gate have caught it?
8. Production costs ₹575 a claim against ₹500 for no model, and retraining does
   not help. Write the first two sentences of the note to the head of claims.
