# Lab 11 — The Skew
### Note for students · read before the lab

> **In one line.** A feature called `claims_in_last_90d` means one thing in the
> data you trained on and another in the service you deployed. You find out
> which, measure what it costs, fix it with one definition shared by both
> sides, and write the test that stops it from ever coming back.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

In Lab 9 your service trusted the client to send `claims_in_last_90d`. Aurora's
claims system is about to stop doing that. The service must work the number out
itself, at the moment a claim arrives, from the claims already on the policy.
That is simple to write. It is also where one of the most common, most
expensive and least visible failures in production ML lives.

You have met this question before. Lab 10's Policy History service answers
"what has this policy claimed?" over 365 days, with its own rule for the
boundary day. The model needs a 90-day count with a different rule. Two teams,
two reasonable definitions of "recent claims": that is how skew starts.

The column in your training data was produced by a nightly SQL job
(`batch_job.sql`). The job was reviewed and merged the same day, and the
column's name says "last 90 days". Read the SQL and you will see what it
actually counts. Then compute the number the way a live service has to, and
put the two side by side.

Every row differs. That alone is not what makes skew dangerous. What makes it
dangerous is that **no offline number can show it**: your Lab 8 evaluation used
the batch column on both sides, so it scored a model on information the model
will never have in production. You will measure the gap between the model *as
evaluated* and the model *as served*, and discover that where it shows up
depends entirely on the threshold you chose.

Then comes the part that hurts. Fix the feature, retrain, and recompute your
Lab 8 business case. Some of what you reported in Lab 8 was the batch column
seeing the future. Your job is to report what is left, honestly.

**Where it sits.** Lab 12 puts your pipeline and service into CI, and the test
you write today becomes a gate that runs on every change. Lab 13 monitors the
fixed model in production. Neither means anything if training and serving
disagree about the inputs.

**Coding agents are allowed from this lab on.** The rule is Module 1's: you
must be able to **defend any line you submit**, whoever typed it. Log which
parts an agent wrote.

---

## What you will build

- **The discovery**: the two definitions side by side, the disagreement
  measured, and the reason written in one paragraph a claims manager could
  follow
- **The damage**: your Lab 8 model scored *as evaluated* and *as served*, in
  AUC and in rupees, at your threshold and at a threshold that automates more
- **One definition**: `features.py`, imported by both the training pipeline
  (a new DVC stage) and the service, and a retrained model with its real
  operating point
- **The v2 service**: the client no longer sends the feature; the service
  computes it from a claims history that is **not** baked into the image
- **The guard**: tests that fail if the skew returns, each shown failing
  on purpose

---

## How to approach it

**Read before you compute.** Part A starts with a SQL file and a data card, not
with code. Most skew is found by reading the job that produced a column, not by
statistics.

**Write the definition in words before you write it in Python.** Five words in
the definition ("other", "filed before", "within", "up to and including", "90
days") each change the number. If your team cannot agree on the sentence, the
code will not settle it for you.

**Measure the damage at more than one threshold.** The skew can look harmless
at one operating point and expensive at another. A report that checks one
threshold has not measured the skew.

**A guard is only proven by watching it fail.** For each test you write, break
the system the way that test is meant to catch, and watch it go red. A test you
have never seen fail is a hope, not a guard.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T5 §4**: what the model may know | Skew is leakage's quieter sibling: the feature exists, but is computed differently | Parts A–B |
| **T5 §5**: the operating point | The threshold decides what errors cost | Part B at two thresholds; Part C re-derives it |
| **T5 §2–3**: reproducibility, versioning | Same inputs, same model; the pipeline is a declaration | Part C: the `features` stage |
| **T5 §7**: what an image guarantees | Data is not code; the context is an attack surface | Part D: the history arrives on a volume |
| **T6**: engineering with coding agents | Tests are the contract; review what you did not write | Throughout: agents allowed, every line defended |

---

## Hints

- **"Why is the online value never larger than the batch value?"** The skew
  report asks it. Answer it from the SQL, not from the numbers.
- **If your online mean is not far below the batch mean,** check whether your
  definition counts the claim itself.
- **At the cost-optimal threshold the damage looks small.** Ask what the model
  does with most claims at that threshold, then rerun the damage report at the
  F1-optimal threshold from your Lab 8 table.
- **In-process tests can pass while the container crashes.** If you moved
  `pyarrow` into the serving dependencies in Lab 10, your v2 image will start.
  If not, it will not. Either way, read the container's logs before you change
  code, and say in the report why the in-process tests could not have told you.
- **The history must not be in the image.** Lab 9 showed you what `COPY . .`
  did with the claims data. The runsheet shows how to give a container data
  without baking it in.
- **Every wait needs a deadline.** A loop polling `/ready` on a container that
  has already crashed will poll forever. It happened while building the
  reference, six minutes of it.

---

## What separates a good report from an adequate one

- An adequate report says the feature was wrong. A good one quotes the SQL,
  gives the definition the team chose in one sentence, and says **what each
  word rules out**.
- An adequate report gives the AUC drop. A good one gives the damage **at two
  thresholds**, in rupees a year, and explains why they differ so much.
- An adequate report says the fix improved the model. A good one reports the
  retrained operating point **with its uncertainty**, and says plainly what
  that does to the Lab 8 business case.
- A good report shows every guard **failing** before it shows them passing.

---

## Questions we will discuss

1. The batch job was reviewed and merged the same day. What would the reviewer
   have needed to know to catch it? Whose job was that?
2. At the cost-optimal threshold the skew barely moved the cost. Does that mean
   it did not matter? Who would it have hurt first?
3. After the fix, the model beats "review everything" in only about 60% of
   resamples. Should Aurora deploy it? What would change your answer?
4. Your end-to-end test compares the service with the pipeline on 60 claims.
   What skew could still get past it?
