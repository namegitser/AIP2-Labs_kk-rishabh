# Lab 13 — Operate It
### Note for students · read before the lab

> **In one line.** Your service goes into production and you replay the year it
> spent there: 24,619 claims, month by month. You watch it live, build the
> three monitors that decide whether the model is still right, and find out
> what each one sees, when, and what it is blind to.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

Everything so far happened before the model met the world. You measured it on
a holdout, gated it in CI and released it behind a canary. Then it went live,
and the only thing anyone knew about it was that it answered.

The model was trained on months 0–11. In production it sees months 12–23, and
the world does not stand still for it. Over that year the claims system changes
in two ways: one that looks alarming and does not matter, and one that quietly
changes what the model's scores mean. Nobody tells the model team about either. Your monitors have to find them, from the signals alone: one from the
inputs, one from the outcomes that arrive a month late. They also have to tell
the two apart.

There is a third thing, which was true from day one: the model does not treat
two groups of customers alike. No drift monitor will ever flag it, because
nothing changes.

**What makes this hard.** Every monitor you build will fire at some point. The
question is which alert means *act*, which means *look*, and which means *this
was always so*. You will write the gate that decides, and then write the note
a claims manager would actually receive.

**Where it sits.** The instrumented service ships through your Lab 12 pipeline.
Lab 15 seals a whole stack off from the internet (rebuilding this observability
stack inside it is one of its stretch goals). Your capstone will be asked the
same question: how would you know if it stopped working?

---

## What you will build

- **An observable service**: OpenTelemetry traces and metrics, and a
  **prediction log** (every input, score and decision), shipped through the
  Lab 12 pipeline with a canary
- **A live view**: Prometheus, Jaeger and a Grafana dashboard on your laptop,
  and a latency objective (SLO) you check against it
- **A replay** of the production year through the router, at 15 seconds a month
- **Three monitors**: input drift (PSI), performance with delayed labels
  (business cost and calibration by slice), and subgroups (the same service for
  English and Hinglish claims)
- **A gate** over all three, shown firing on each, and **a decision**: what
  Aurora should do, in rupees

---

## How to approach it

**Telemetry and monitoring answer different questions.** The dashboard tells
you whether the *service* is healthy right now. Whether the *model* is still
right needs outcomes, and outcomes arrive late. Keep asking of each number:
could I have known this on the day?

**Build the monitors before you look at the answers.** Write `psi`,
`calibration_slices`, `business` and `subgroups`, pass the tests, then run the
year. A monitor tuned after you have seen the drift is a monitor that knew
where to look.

**An alert is a claim.** For every alert, ask what it says happened, what you
would do about it, and whether it would still fire if nothing were wrong.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T7 §3**: observability | Traces, metrics, logs; OpenTelemetry; the prediction log | Part A |
| **T7 §4**: SLOs and error budgets | A number you promise, and a budget you spend | Part B |
| **T7 §5**: drift: data, concept, label | Three things, three detectors, and label delay | Part C |
| **T7 §6**: aggregates hide subgroups | A fairness screen needs no labels | Part C |
| **T7 §7**: incidents | Mitigate first; a kill switch; the blameless note | Part D |
| **T5 §5**: the operating point | The threshold decides what errors cost | everywhere: the model is monitored *at its threshold* |

---

## Hints

- **Telemetry costs something.** Measure v2 against v3 before you decide it
  does not matter. The reference lost 6–21% of throughput under load, and nothing
  measurable at one client. One round of the A/B could not tell those apart.
- **The labelled month is one behind.** "As of month 15" means inputs to month
  15, outcomes to month 14.
- **Some slices are off from the first day.** A calibration alert on *level*
  fires every month and teaches the team to ignore it. Alert on *change*.
- **One month of cost is noise.** One wrongly paid claim moves a month by about
  ₹50 a claim. Average over three months.
- **The loudest alert is not the most important one.** Find out what the
  feature that drifts most actually does to the outcome before you act on it.
- **At the deployed threshold almost every claim is reviewed.** So some
  failures cost little *here*. Ask what they would cost at a threshold that
  automated more.

---

## What separates a good report from an adequate one

- An adequate report shows a dashboard. A good one states an **SLO**, reports
  whether it held month by month, and says what would fix it.
- An adequate report lists alerts. A good one gives **the first month each
  monitor fired**, and separates *drift*, *a standing property of the model*,
  and *a false alarm*.
- An adequate report says "concept drift at month 14". A good one says **which
  claims**, how it was found without being told where to look, and why the
  input monitor could not have found it.
- A good report ends with **a decision in rupees**: keep, retrain or switch
  off, with the measurement behind it.

---

## Questions we will discuss

1. Your input-drift monitor fired loudly on a feature that did not matter, a
   month after the performance monitor had already found the real change.
   Would you keep it? At what threshold?
2. The subgroup alert fired in month 12 and never stopped. It is not drift.
   Whose job is it, and what should Lab 12's gate have done about it?
3. Labels arrive a month late here. In some businesses they take a year, or
   never arrive for the claims you auto-approved. What would you monitor then?
4. The model costs more than reviewing everything. Retraining does not fix it.
   Who decides to switch it off, and what do they need to see?
