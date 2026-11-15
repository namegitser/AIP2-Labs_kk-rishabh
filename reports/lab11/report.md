# Lab 11 — The Skew · report

Team `AIP2-Labs_kk-rishabh`. Every number below is in a file in `reports/lab11/`, named in brackets.

## 1 · Discovery: the SQL line and our definition

The batch job (`labs/lab11/batch_job.sql`) computes:

```sql
COUNT(*) OVER (PARTITION BY c.policy_id ORDER BY c.claim_date
               RANGE BETWEEN INTERVAL '90' DAY PRECEDING AND INTERVAL '90' DAY FOLLOWING)
```

It counts every claim on the policy dated within 90 days **either side** of this claim, **including the claim itself**, and, because a `RANGE` frame treats same-date rows as peers, same-day claims filed later. The name and `DATA_CARD.md` ("claims on the same policy in the last 90 days") promise only the past.

**Our definition** (`labs/lab11/features.py`): *the number of other claims on the policy, filed before this one, dated within the 90 days up to and including its date; 0 for a policy with no earlier claims.*

| Word | Rules out |
|---|---|
| other | the claim itself (the batch value is ≥ 1 on every row) |
| filed before (smaller claim-id sequence) | later claims, including same-day claims filed after it; the date alone cannot order same-day claims, the id can |
| up to (0 ≤ Δ days) | claims filed earlier but dated later than this one |
| including its date | nothing extra: admits same-day claims filed earlier (a choice; excluding them is also defensible) |
| 90 days, inclusive | claims dated 91+ days earlier |

**Compare** [`compare.txt`]: of 45,365 claims, batch ≠ online on **100.0%**; on **22.4%** by more than the self-count; mean **1.533 vs 0.266**; online > batch on **0** rows. Without the self-count, batch says 0.533 other claims on average: **half of what the model learned as "recent claims" had not happened yet**.

**Why online can never exceed batch**: every claim our definition counts is on the same policy and dated in [d − 90, d], which lies inside the batch frame [d − 90, d + 90]; the batch frame also contains the claim itself, which ours never counts. So online ≤ batch − 1 on every row.

## 2 · The damage at two thresholds

Lab 8 model (trained on the batch column), holdout n = 3,796, scored **as evaluated** (batch column) and **as served** (point-in-time value):

| Threshold | AUC | Automated | Reject recall | Bad claims paid | ₹/claim | Decisions changed | ₹/yr at 2,000 claims/day |
|---|---|---|---|---|---|---|---|
| **0.014** cost-optimal [`damage_cost_opt.txt`] | 0.9224 → **0.8984** | 2.4% → 2.6% | 0.998 → 0.997 | 1 → 2 | ₹494 → **₹511** | 13 | **+₹1.22 crore** |
| **0.194** our F1-optimal [`damage_f1_optimal_0194.txt`] | 0.9224 → **0.8984** | 83.4% → 86.0% | 0.764 → **0.645** | 149 → **224** | ₹3,722 → **₹5,783** | 102 | **+₹150.43 crore** |
| 0.225 (reference's F1 threshold) [`damage_second_threshold.txt`] | 0.9224 → 0.8984 | 84.3% → 86.8% | 0.735 → 0.620 | 167 → 240 | ₹4,173 → ₹6,258 | 100 | +₹152.20 crore |

(The 0.225 row was run first; the rubric asks for our own F1-optimal threshold, so we re-ran at 0.194 **before** retraining.)

**Why they differ.** At 0.014 the model sends 97–98% of claims to review, so a worse ranking hardly matters: a reviewer sees nearly every claim anyway, and only 13 decisions change. At 0.194 it auto-approves 83–86% of claims, so the ranking alone decides which bad claims get paid unseen, and 75 more bad claims slip through. The cost of the skew is the feature error multiplied by how much the business trusts the model.

**Two things the table hides.** (a) The skew is one-directional: the served value is always smaller, so `p_reject` falls and automation rises at both thresholds; the skew makes the model over-trust claims. (b) At its own cost-optimal threshold, the Lab 8 model as served costs **₹511 a claim, more than reviewing everything (₹500)**. Deployed as evaluated, it would have lost money against having no model.

## 3 · One definition, retrained, and the honest business case

`dvc.yaml` now has a `features` stage (`build_features.py`, which imports `features.py`); `train` depends on its output **and on `features.py`**; `labs/lab08/params.yaml` reads `artifacts/features/claims_features.parquet` (run `point-in-time-v2`). `dvc repro`: `features → train → operating_point → bundle`. Nothing else counts claims: the service imports the same module (§4).

**Retrained model** [`operating_point_v2.txt`]: holdout AUC **0.9138** (Lab 8 as evaluated 0.9224; as served 0.8984); bundle `claims-triage-f923f55e2a0d`.

| Policy | Threshold | ₹/claim | Automated | Bad claims paid |
|---|---|---|---|---|
| review everything | — | 500 | 0% | — |
| F1-optimal | 0.177 | 3,673 | 83.5% | 160 |
| **cost-optimal** | **0.017** | **492** | **6.4%** | **2** |

**Uncertainty** [`bootstrap.txt`], 1,000 resamples at the fixed threshold 0.017: **₹466–528** (95%); beats reviewing everything in **68.0%** of resamples. The whole margin rests on 2 bad claims paid in 3,796.

**Business case, restated.** Lab 8 reported a cost-optimal model at ₹494 a claim, but that figure was computed on a feature that saw the future; as it would have been served, the same model cost ₹511, worse than reviewing everything. The honest retrained model costs ₹492 a claim (95% interval ₹466–528) and beats reviewing everything in only 68% of resamples, so **we cannot claim it saves money**. Its defensible use today is to order the review queue, not to automate approvals.

## 4 · The v2 service, and why a container can crash while in-process tests pass

`labs/lab11/app.py`: the client sends `policy_id` (`AUR-` + 7 digits) and `claim_date` (a `date`); a client-side `claims_in_last_90d` is refused with a 422 (`extra="forbid"`). The service computes the feature with `features.claims_in_last_90d` from a history loaded at startup from `HISTORY_PATH`; `/ready` reports the model and the 19,929 policies loaded. Contract v2: **18/18 in-process** [`contract_v2_inprocess.txt`] and **18/18 against the container** [`contract_v2_container.txt`].

**History not in the image** [`contract_v2_container.txt`]: the `.dockerignore` allowlist does not admit `artifacts/features/`; `ls /data` in the bare image gives *No such file or directory*; the running container sees `history.parquet` only through the named volume `claims-history-lab11`, mounted read-only (`rw=false`).

**Why it did not crash, and why it would have.** Reading parquet needs `pyarrow`. Lab 10 moved it into the base `[project] dependencies`, which is all the image installs (`--no-default-groups`), so our v2 image started first time. Before Lab 10 it sat in the `train` group: the course container installs every group, so the in-process tests would have passed, while the image, built from the serving set only, would have crashed at startup with `Unable to find a usable engine; tried using: 'pyarrow'`. In-process tests run in the development environment and prove nothing about imports in the serving image; only building and starting the image does.

## 5 · The four guards and the two red demos

`test_no_skew.py`: **4/4** [`guards.txt`].

| Guard | How it checks |
|---|---|
| service uses the shared definition | `app.F is features`; no `claims_in_last_90d` of its own; a spy on `features.claims_in_last_90d` must be called by a real `/predict` |
| training features equal online | 2,000 sampled rows of the feature table = the online function |
| definition never sees the future | 500 claims on multi-claim policies: delete every claim filed after each, recompute, nothing may change (≥ 50 must have a later claim within 90 days, so the test has teeth) |
| service reproduces the pipeline | 300 real holdout claims through `/predict/batch`; `p_reject` = `predictions.parquet` to 6 dp |

**Red demos** [`red_demos.txt`], each failing exactly one guard:

- **Red 1, training back on the batch column**: the end-to-end guard fails, with service and pipeline disagreeing on **75 of 300** holdout claims. The other three pass: the feature table, the definition and the import are all still correct; only the model is not trained on them. (Only 75, not ~300. Our likely explanation, not verified: the batch-trained model never saw a 0, so it may have no split between 0 and 1.)
- **Red 2, centred window**: the no-future guard fails (**147 of 500** values change when the future is deleted). Training-equals-online and end-to-end **still pass**: both sides use the same wrong definition, and our test history contains the future, so they agree. Consistency is not correctness.

Both put back: `dvc status` clean, 4/4, bundle `f923f55e2a0d`.

## 6 · One surprise, one negative result

**Surprise.** The centred-window model (Red 2) has prediction fingerprint `5e8ad77559b8`, **bit-identical to our Lab 8 model**. Centred-without-self equals batch − 1 on all 45,365 rows (verified), and gradient-boosted trees are unchanged by a constant shift of a feature. So the Lab 8 model was exactly a model of the centred window.

**Negative result.** Fixing the skew did not produce a model that demonstrably saves money: ₹492 vs ₹500, beaten by reviewing everything in 32% of resamples. The point estimate is also no worse than Lab 8's ₹494, so the fix did not "cost" us rupees at this threshold. What it removed was a model that, as served, would have cost ₹511.

*Agent use: see `agent_log.md`. Rows 3–8 (B2 re-run, all of Parts C and D) were written by Claude Code and must be reviewed and defended by the team before submission.*
