# Lab 12 — Ship It Continuously
### Note for students · read before the lab

> **In one line.** Every change to your claims service goes through one pipeline:
> it is linted, rebuilt from code and data, tested, gated on what it is worth,
> packaged, and released to 10% of traffic before everyone gets it. You prove
> the pipeline catches regressions by committing them on purpose, and you time
> how long it takes to undo a bad release.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

After Lab 11 your service is correct, reproducible and guarded. It is also
deployed by a person typing `docker run`, on the day they remember, from
whatever happens to be on their laptop. Every one of the failures you have met
so far would get through that process: the leak (Lab 8), the unseeded model
(Lab 8), the missing dependency (Lab 11), the skew (Lab 11). Each was caught
because *you* ran a check. A system that depends on somebody remembering to run
a check will, one day, not have it run.

Continuous integration takes the remembering away: the checks run on every
push, the same way every time, and a red build blocks the release. Continuous
delivery takes the courage away: releases become small, frequent and
reversible, so none of them is an event.

For a model there is one more thing. Tests say the code does what it says.
They cannot say the **model** is still worth deploying. That needs an
**evaluation gate**, a test that fails when the model gets worse, and you will
find out today that choosing its bounds is harder than writing it.

**Where it sits.** Lab 13 ships its instrumented service through this pipeline
and watches it in production. From here on, nothing reaches "production" except
through the pipeline.

---

## What you will build

- **A runner on your team's "production" laptop**: a GitHub Actions runner
  inside the course container. GitHub decides *when* to run; your laptop does
  the work, so the data never leaves it
- **The pipeline**: `lint → reproduce → test → eval-gate → image → deploy`. CI
  **rebuilds** the model from code and data and checks that it is the model
  the commit claims. It never trusts a model file somebody uploaded
- **The evaluation gate**: `gate.yaml`, your bounds on what the model must
  achieve, each with the measurement it came from
- **The canary judge**: `judge()`, which decides whether a new version,
  serving 10% of real traffic, is promoted or rolled back
- **Evidence**: red builds for four different regressions, a canary that
  refused a bad release the tests had passed, and a timed rollback

---

## How to approach it

**Decide which laptop is production, now.** It hosts the runner, the registry
and the service. It must be on, awake and running `runner.sh run` for the whole
lab. The other two laptops push code; they do not deploy.

**Get one green run before you write anything clever.** The first push has a
few ways to fail that have nothing to do with your code (a YAML typo, a
registry that is not running yet). Get the plumbing green with the reference
gate bounds, then make the gate yours.

**A check is only proven by watching it fail.** Same rule as Lab 11. For every
stage, commit the regression it exists to catch, and watch that stage (and no
earlier one) go red.

**Measure the canary's noise before you judge it.** Run the same image as
canary and baseline several times, and look at how much the numbers move when
*nothing* is different. A rule tighter than the noise rolls back good
releases. A rule looser than the regression lets bad ones through.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T7 §1**: CI/CD for ML | The eval gate is a first-class test; CI builds artefacts, never trusts them | Parts A–B |
| **T7 §2**: deployment strategies | Canary vs blue/green vs shadow; rollback is a rehearsed procedure | Parts C–D |
| **T5 §2**: reproducibility is testable | Same inputs, same model | `reproduce`: Lab 8's clean clone, on every push |
| **T5 §8**: load and latency | Latency depends on load; compare like with like | Part C: the baseline pool |
| **T6 §4**: green is not right | Tests are a sample of the spec | Part B: all tests pass, the gate fails |

---

## Hints

- **A colon inside a step name can break the whole workflow.** GitHub then
  shows a failed run with no jobs and only "workflow file issue". Check the
  YAML parses before you push (RUNSHEET 1.4).
- **Your first run may fail at the image push.** Nothing has started the
  registry yet. The fix belongs in the pipeline, not in your memory.
- **Compare the canary with the baseline, not with stable.** With 10% of the
  traffic, the canary queues less than stable does. In the reference run an
  *identical* canary looked twice as fast as stable.
- **The cheapest model is not always the best one.** One regression in Part B
  lowers the cost per claim while making the model worse. Find out which of
  your bounds catches it.
- **After a rollback, `main` still holds the bad commit.** The next push ships
  it again. Roll back in production, then revert in git.
- **GitHub sometimes waits a minute before it hands your runner the next job.**
  Same workflow, same laptop: 2 minutes one run, 5 the next. Those gaps are
  GitHub's.

---

## What separates a good report from an adequate one

- An adequate report shows a green pipeline. A good one shows **four red builds**,
  each stopped at the stage built to catch it, with the time from push to red.
- An adequate report lists the gate's bounds. A good one gives **the
  measurement behind each bound**, and names a regression that the gate would
  still let through.
- An adequate report says the canary works. A good one shows the **noise**
  (same image, several runs), the rule chosen against it, and the regression
  it caught that every test had passed.
- A good report compares the two ways back, a rollback and a revert through
  CI, **in seconds**, and says which one a person under pressure should reach
  for first.

---

## Questions we will discuss

1. The runner executes whatever the workflow file says, on your laptop, with
   access to Docker. Who can change that file? What would you need to do before
   letting a stranger open a pull request?
2. Your gate passed a model that costs ₹498 a claim against a no-model cost of
   ₹500. Is a ₹2 margin a pass? What would a more honest bound look like?
3. The canary caught a slow image that every test passed. What else could only
   a canary catch? What could even a canary not catch?
4. A rollback took seconds; a revert through CI took minutes. Why would you
   still want the revert?
