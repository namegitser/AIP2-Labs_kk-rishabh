# Lab 12 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| CI, CD, and what each removes | the whole lab | T7 §1 |
| A runner, and where it runs | Setup | T7 §1 |
| CI builds the model | `reproduce` | T7 §1, T5 §2 |
| The eval gate | `gate.yaml` | T7 §1 |
| Immutable, traceable images | `image` | T7 §1, T5 §7 |
| Canary, baseline, shadow, blue/green | Part C | T7 §2 |
| Noise before rules | Part C | T7 §2, T5 §8 |
| Fidelity: served = evaluated | `canary_check.py` | T7 §2, T5 §4 |
| Rollback vs revert | Part D | T7 §2 |
| Zero downtime is not zero dropped | Part D | T7 §2 |

---

## CI, CD, and what each removes

**Continuous integration** runs every check on every change, the same way,
without anyone deciding to. It removes *remembering*. **Continuous delivery**
makes every green change releasable, and releases small, frequent and
reversible. It removes *courage*. The two failures they prevent are the two
you have already met: a check nobody ran, and a release nobody dared undo.

---

## A runner, and where it runs

GitHub Actions is two things: an **orchestrator** on GitHub (which job, when,
in what order, and the logs), and **runners** that execute the jobs. GitHub
rents you runners on its own machines. Today your runner is on your laptop, in
the course container:

| | GitHub's machines | Your runner |
|---|---|---|
| The data | would have to be uploaded to GitHub | never leaves the laptop |
| Environment | a fresh Ubuntu VM: you rebuild yours in every job | the course container: identical to your work |
| "Deploy" | cannot reach your laptop | is the laptop's Docker |
| Cost | minutes counted against a quota | free |
| Risk | GitHub's problem | **yours**: the runner runs whatever the workflow says, with root-equivalent Docker access |

That last row is why the runner goes on a **private** repository only. On a
public one, a stranger's pull request is a program that runs on your laptop.
The course VM, when it arrives, runs the same runner.

---

## CI builds the model

CI never trusts a model file somebody uploaded. `reproduce` pulls **only the
raw data**, rebuilds every artefact from the committed code, checks that the
result is the model the commit says it is (`same_model.py`: the prediction
fingerprint against the committed `metrics.json`), and only then publishes it
for the later jobs.

Two reasons, one technical and one of principle:

- **Your DVC store is per laptop.** The runner can see only the production
  laptop's `.dvcstore`. A model a teammate built and pushed to their own store
  does not exist as far as CI is concerned. Rebuilding makes that irrelevant.
- **A binary is a claim; a build is evidence.** If CI deploys what a person
  uploaded, then CI is testing that person's laptop. Lab 8's clean clone
  becomes a check that runs on every push.

`DIFFERENT` from `same_model.py` means someone changed code or parameters and
committed without `dvc repro`. The metrics in the repo then describe a model
nobody can build from it.

---

## The eval gate

A test says the code does what it says. An **evaluation gate** says the model
is still worth deploying. Three questions, three kinds of bound:

| Question | Bound | Why |
|---|---|---|
| Still good at its job? | a **floor** on ranking quality (AUC) | the business metric alone is noisy on a few thousand claims |
| Still worth having? | a **ceiling** on cost per claim at the **no-model** cost | a model that loses to reviewing everything should not ship |
| Suspiciously good? | a **ceiling** on AUC | Lab 8's leak scored 0.997; too good is a bug until shown otherwise |

**Where a bound comes from.** From a measurement, never a wish. Set at today's
value, a bound fails on noise. Set far below it, it never fires. Module 1's
rule: about one standard error of headroom. Write the source next to each
bound, because in six months nobody will remember why it is 0.905.

**Measured.** `learning_rate: 0.5` passed every test and **lowered** the cost
per claim to ₹492, against the honest model's ₹498. It also dropped AUC to
0.891. A cost-only gate would have shipped a worse ranker, because a cost
optimised on the same 3,796 holdout claims is noisy. The AUC floor caught it.

---

## Immutable, traceable images

An image is tagged with **the commit that built it**, and that tag is never
reused. `latest` names a different build tomorrow: you cannot roll back to it,
audit it, or say what is running. The deploy step **pulls** what CI pushed and
never rebuilds, so what was tested is what runs. The registry here is on your
laptop (`localhost:18050`); in industry it is ECR, GCR, GHCR or Harbor. The
commands do not change.

---

## Canary, baseline, shadow, blue/green

| Strategy | What happens | Catches | Costs |
|---|---|---|---|
| **Blue/green** | two full environments; switch all traffic at once | "does it start" | double the capacity; every user at once if it is wrong |
| **Canary** | a small share of real traffic to the new version, judged, then all or nothing | runtime regressions on real inputs | a few users see a bad version briefly |
| **Canary + baseline** | the old version, freshly started, given the **same** share | the same, compared fairly | one more container during the check |
| **Shadow** | every request also goes to the new version; its answers are discarded | *decision* differences, claim by claim, at zero user risk | double the compute; side effects must be disabled |

**Why the baseline.** Measured today: with 10% canary, 10% baseline and 80%
stable, all running the *same* image, stable's p95 was about **twice** the
canary's. Stable carries eight times the load and queues more. Judged against
stable, an identical canary looks fast, and a slow one looks normal. The rule
`canary p95 > 2 × stable + 5 ms` caught the slow image in **1 of 12** runs.
Against a baseline, the same rule caught it in **11 of 12**, and flagged 0 of 12
identical releases.

---

## Noise before rules

A rule is a decision about noise. Before you write one, run the thing with
**nothing** different, several times, and look at the spread:

| 12 runs, same image | canary / baseline p95 |
|---|---|
| min · median · max | 0.60 · 0.99 · 2.31 |

A threshold inside that spread rolls back good releases. The reference chose
`> 2 × baseline + 5 ms`: the slack absorbs the one run where the baseline
happened to be very fast (7.4 ms), and the slow image sat at 2.3–5.3×. About
40 requests reach the canary per check. More requests shrink the noise and
lengthen the check: that trade-off is yours to make.

On 40 claims the **automation rate** of identical pools swung from 2% to 19%.
Rates on small samples cannot tell you much. Exact re-scoring can.

---

## Fidelity: served = evaluated

`canary_check.py` re-scores every claim the canary served, in-process, with the
same service code (`labs/lab11/app.py`), the bundle CI evaluated and the
history in the checkout. Any difference at all is not the model. It is the
**image, the environment or the data**. That is Lab 11's skew, checked on the
live system.

Measured: with the production history volume replaced by a copy that stopped
two weeks early, **3 of 42** canary scores differed (max |Δp| 0.10), and the
release was refused. Stable was unaffected only because it had loaded the
history before the swap. Its next restart would not have been.

---

## Rollback vs revert

| | `deploy.py rollback` | `git revert` + CI |
|---|---|---|
| Measured | **6.3–6.7 s** | **2 m 10 s** (up to ~5 min) |
| How | restart the *stopped* previous container, wait for healthy, switch | a new commit, the full pipeline, a canary |
| Leaves `main` | still holding the bad change: the next push ships it again | correct |
| Use it | first, under pressure | always, right after |

Keeping the previous version **stopped rather than deleted** is what makes a
rollback cost a container start instead of a rebuild. A rollback you have not
timed is not a plan.

---

## Zero downtime is not zero dropped

The router reloads gracefully: in-flight requests finish, new ones go to the new
configuration. Measured under 8 clients across two releases and two rollbacks:
**1 of 15,892** requests failed, with `RemoteProtocolError`. An old nginx worker
closed a kept-alive connection just as the client sent on it. It never appears
in nginx's log, because nginx never received it. The fix is on the client: a
single retry of a request that is safe to repeat. Scoring a claim is safe to
repeat; paying one is not.
