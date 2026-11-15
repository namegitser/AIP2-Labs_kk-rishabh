# Lab 11 — Concepts
### Keep this open while you work

| Concept | In the code | In the theory |
|---|---|---|
| Training–serving skew | `skew_report.py` | T5 §4.2 |
| Point-in-time correctness | `features.py` | T5 §4 |
| SQL window frames | `batch_job.sql` | — |
| Why offline evaluation cannot see skew | `skew_report.py --damage` | T5 §4.2 |
| Damage depends on the threshold | Part B | T5 §5 |
| One definition, two call sites | `features.py`, `build_features.py`, `app.py` | T5 §3 |
| Uncertainty on a small number of events | `bootstrap.py` | T5 §5.3 |
| Data is not code: volumes | Part D | T5 §7 |
| Serving dependencies vs the dev environment | `pyproject.toml` groups | T5 §7 |
| A guard proven by failing | `test_no_skew.py` | T6 |

---

## Training–serving skew

**What it is.** A feature computed one way when the training data was built and
another way when the model serves a request. Same name, same type, same range,
different meaning. The model learned a relationship with the training version
and is then fed the serving version.

**Why it is so common.** The two computations are usually written by different
people, in different languages, at different times: a SQL job for the
warehouse, Python in the service. Each is reviewed on its own. Nobody reviews
them against each other.

**Why it is so expensive.** It is invisible to every check that uses only the
training data. The model's offline AUC, its operating point and your business
case are all computed on the training version of the feature, so they describe
a model that will never run.

---

## Point-in-time correctness

A feature value for an event at time *t* may use **only information that
existed at *t***. For a claim filed on 12 March, the count of other claims
cannot include one filed on 20 March, however it is spelled in SQL.

In this dataset "existed at *t*" means *filed before this claim*, and claim ids
are assigned in filing order (DATA_CARD). Two claims can share a date, so the
date alone cannot tell you which was filed first. The id can.

The test of point-in-time correctness is simple, and it is one of your guards:
**delete everything that happened after the event, recompute, and nothing may
change.**

---

## SQL window frames

```sql
COUNT(*) OVER (PARTITION BY policy_id ORDER BY claim_date
               RANGE BETWEEN INTERVAL '90' DAY PRECEDING
                         AND INTERVAL '90' DAY FOLLOWING)
```

For each row, this counts every row in the same partition whose `claim_date`
lies within 90 days **either side** of this row's date, **including the row
itself**. Change the frame and the meaning changes:

| Frame | Counts |
|---|---|
| `90 DAY PRECEDING AND 90 DAY FOLLOWING` | past and future, including itself (the batch job) |
| `90 DAY PRECEDING AND CURRENT ROW` | the past 90 days, including itself, and any same-day claims filed *after* it |
| a self-join: other claims on the policy with a smaller `claim_id` and a date within 90 days before | only claims filed earlier, which is what serving can know |

A `RANGE` frame treats rows with equal `ORDER BY` values as peers, so "current
row" includes every claim on the same date. Frames are one of the most
misread parts of SQL, and the column name is not a specification.

---

## Why offline evaluation cannot see skew

Lab 8's evaluation took the holdout rows **from the same table** the model was
trained on, so the holdout's `claims_in_last_90d` was also the batch version.
Training and evaluation agreed with each other, and both disagreed with
production. The only way to see skew offline is to **construct the serving
value** and score the model with it, which is what `skew_report.py --damage`
does.

Measured on the reference: AUC 0.9218 as evaluated, **0.9025 as served**.

---

## Damage depends on the threshold

At the cost-optimal threshold (0.018) the reference model sends about 86% of
claims to review. A worse ranking barely matters when nearly everything is
reviewed anyway: ₹466 → ₹482 a claim.

At the F1-optimal threshold (0.225) the model auto-approves ~84% of claims, and
now the ranking decides which bad claims slip through: reject recall **0.750 →
0.631**, ₹3,771 → **₹6,059** a claim, about ₹167 crore a year.

A skew measured at one threshold has not been measured. Any team that later
moves the threshold to automate more walks into the larger number.

---

## One definition, two call sites

```
features.py  ──►  build_features.py  ──►  training table  ──►  model
     │
     └───────►  app.py  (per request)  ──►  the same feature, at serving time
```

The fix for skew is not "write the serving code carefully". It is **having only
one piece of code** that defines the feature, called from both places. If the
definition changes, both change together, and the model is retrained on the
new meaning because `features.py` is a dependency of the `train` stage.

This is the core idea behind feature stores. At this scale, a Python module
imported twice is the whole feature store.

---

## Uncertainty on a small number of events

After the fix, the cost-optimal threshold auto-approves 6.6% of claims and pays
out **2** bad claims on the 3,796-claim holdout. The model's entire margin over
"review everything" rests on two events. `bootstrap.py` resamples the holdout
1,000 times at the fixed threshold: **₹465–550** (95%), beating ₹500 in **59.5%**
of resamples. That is not evidence that the model saves money.

This is not a failure of the fix. The fix revealed that some of the Lab 8
saving came from the batch column seeing the future. Report the honest number.

---

## Data is not code: volumes

The service needs the claims history. Baking it into the image repeats Lab 9's
finding (customer data inside a shipped artefact), and the image would go stale
with every new claim. Instead the history reaches the container at run time on a
**Docker volume**, mounted read-only at `/data`.

Why a *named volume* filled with `docker cp`, and not `-v ./artifacts:/data`?
Your `docker` commands run inside the course container but are executed by your
laptop's Docker engine. A bind mount's source path is resolved **on the
laptop**, where `/workspace/...` does not exist. A named volume and
`docker cp` involve no host paths, so they behave identically on macOS,
Windows and Linux.

In production the history would be a database or a feature store the service
queries. The principle is the same: the image carries code and model, never
the data.

---

## Serving dependencies vs the dev environment

`pyproject.toml` separates what the service needs (`[project] dependencies`)
from groups for training, versioning and development. The course container
installs **every group**; your service image installs **only the base set**.
So a test that passes in the course container proves nothing about imports in
the image.

The v2 service reads a parquet file, and reading parquet needs **pyarrow**.
Until Lab 10 it lived in the `train` group: in-process green, in the image a
crash at startup (measured: `Unable to find a usable engine; tried using:
'pyarrow'`). Lab 10's service needed the same fix, so your team has probably
already made it: `pyarrow` in `[project] dependencies`, `uv lock` inside the
course container (the pin does not change, only its group), image rebuilt.
Check that it is so before you blame anything else.

---

## A guard proven by failing

A test that has never failed has not been shown to detect anything. For each
guard, write down the change it exists to catch, make that change, and watch it
go red:

| Break it by… | Should fail |
|---|---|
| pointing `data.path` back at `data/claims/claims.parquet`, then `dvc repro` | the end-to-end test: the service (point-in-time) and the pipeline (batch) now disagree |
| making the window centred in `features.py`, then `dvc repro` | the no-future test. (Why does the training-equals-online test **still pass**?) |

Put everything back and rerun until 4 / 4.
