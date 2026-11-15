# Lab 11, part by part: what · why · how · production

This file walks Lab 11 ("The Skew") from setup to Part D. For each part it covers
**what** the lab asks, **why** it matters, **how** it works (down to the line of
SQL or numpy), what **we** measured, and **how the same thing is done in
industry**.

Sources: `OVERVIEW.md`, `README.md`, `CONCEPTS.md`, `CODE_GUIDE.md`,
`RUNSHEET.md`, `START_HERE_LAB11.md`, the provided code in `labs/lab11/`, and our
evidence in `reports/lab11/`.

**Numbers.** "Ours" means measured by our team and saved in `reports/lab11/`.
"Reference" means the course's reference solution (README targets), used only
where we have no measurement yet. The two are never mixed in one claim.

| Part | One line | Status (15 Nov 2026) |
|---|---|---|
| Setup | pipeline green, roles, agent log | `agent_log.md` has rows for all agent work (times/tokens not recorded) |
| **A** | read the SQL, write the definition, compare | done: `compare.txt` (100% differ, means 1.533 vs 0.266) |
| **B** | price the skew at two thresholds | done; B2 re-run at **our** F1-optimal **0.194** before retraining (`damage_f1_optimal_0194.txt`); the 0.225 run is kept |
| **C** | one definition in the pipeline, retrain, honest business case | done: AUC **0.9138**; cost-optimal 0.017 → **₹492, 6.4%**; bootstrap **₹466–528**, beats review-everything in **68.0%** |
| **D** | v2 service, container with history on a volume, four guards, two red demos | done: contract **18/18** in-process and vs container; guards **4/4**; each red fails exactly one guard |

---

## 0 · The big picture in five sentences

1. The model was trained on a column called `claims_in_last_90d` produced by a
   nightly SQL job.
2. That job actually counts claims **90 days either side** of each claim,
   **including the claim itself**, so the training data contains information
   from the future.
3. From next month the service must compute the number itself, at request time,
   when the future does not exist yet. That gives a different, smaller number.
4. The model learned "this many recent claims means this much risk" on the
   inflated number and will be fed the honest one. That is **training–serving
   skew**, and no offline metric could see it, because training and evaluation
   both used the inflated column.
5. The fix is **one function** (`features.py`) used by both the training
   pipeline and the service, a retrain on the honest feature, an honest
   restatement of the business case, and **tests that go red** if the two
   sides ever split again.

```
                   BEFORE (Labs 8–10)                          AFTER (Lab 11)

 batch_job.sql ──► claims.parquet ──► train ──► model     claims.parquet ──► build_features.py ──► train ──► model
 (SQL, centred window)                                                         │ imports
                                                                              features.py  ◄── THE definition
 client ──► sends claims_in_last_90d ──► app.py ──► model                      │ imports
 (whatever the client computed)                                    client ──► app.py (computes it from /data history)
```

---

## Setup · before you sit down

### What
- Unzip the Lab 11 drop, commit, push; teammates pull.
- `dvc repro` must be green and `artifacts/lab08/operating_point.json` must exist,
  because Lab 11 measures **our** Lab 8 model at **our** threshold.
- Tag the starting state `lab09` (Part B's troubleshooting rebuilds the old
  model from that tag).
- Start `reports/lab11/agent_log.md`: coding agents are allowed from this lab
  on, but every line must be defensible and agent-written code must be logged.

### Why
Everything in Part B compares "the model as evaluated" with "the model as
served". That comparison is only meaningful if the model in
`artifacts/lab08/` is exactly the Lab 8 model trained on the batch column. A
red pipeline or a missing operating point means you are measuring something
else.

### How (what happened on our side)
- The Lab 11 files were unpacked locally but not committed when a teammate
  pushed the same files. `git pull` refused to overwrite them. We checked that
  13 files were byte-identical and that the 14th (`features.py`) was the
  untouched starter, removed them, and pulled cleanly.
- The local `dvc.lock` showed a different `model.joblib` hash from the committed
  one, but the `predictions.parquet` hash was unchanged, so it was the same Lab 8
  model (only the pickle bytes differed). `dvc status` was clean before Part C.

### In production
The equivalent is a **reproducible baseline**: before any change is evaluated,
the current production model is pinned by version (model registry entry, git
tag, data snapshot). Comparisons are always "candidate vs pinned champion", never
"candidate vs whatever is on my laptop".

---

## Part A · Discover (A1–A3)

### What
- **A1.** Read `batch_job.sql` and the column's line in `DATA_CARD.md`. Say what
  the job counts and what the name promises.
- **A2.** Write the definition in words, then implement `claims_in_last_90d()` in
  `features.py`.
- **A3.** Run `skew_report.py --compare`. Report the disagreement and explain why
  the online value can never be larger than the batch value.

### Why
**Most skew is found by reading, not by statistics.** The column was added in
2024 "for the fraud team", reviewed and merged the same day. The reviewer saw a
plausible window function and a sensible name. Nobody compared it with how the
number would be computed at serving time, because at the time nobody computed
it at serving time: the client sent it.

### How: A1, reading the SQL

```sql
COUNT(*) OVER (
    PARTITION BY c.policy_id          -- only claims on the same policy
    ORDER BY c.claim_date             -- ordered by date, not by filing order
    RANGE BETWEEN INTERVAL '90' DAY PRECEDING
              AND INTERVAL '90' DAY FOLLOWING   -- ← the bug
) AS claims_in_last_90d
```

Read the frame clause word by word:

| Part of the SQL | What it does | Consequence |
|---|---|---|
| `PARTITION BY policy_id` | restricts counting to the same policy | correct |
| `ORDER BY claim_date` | orders by date only | two claims on the same date are indistinguishable: you cannot tell which was filed first |
| `RANGE` (not `ROWS`) | rows with equal `claim_date` are **peers**, all inside the frame together | same-day claims filed *after* this one are counted |
| `90 DAY PRECEDING` | 90 days back | what the name promises |
| `90 DAY FOLLOWING` | **90 days forward** | counts claims that had not happened yet when this claim was filed |
| `COUNT(*)` over a frame that contains the current row | the row counts itself | every value is at least 1 |

The data card says: *"Claims on the same policy in the last 90 days, from the
batch job."* So:

> **A1 answer (two sentences).** The batch job counts every claim on the same
> policy whose date lies within 90 days **before or after** this claim's date,
> including this claim itself. The name and the data card promise only the
> claims in the **last** 90 days, meaning the past, which is all a live system
> can know when a claim arrives.

**Other SQL frames, to understand what each word changes**:

| Frame | Counts |
|---|---|
| `90 PRECEDING AND 90 FOLLOWING` | past + future + itself (**the batch job**) |
| `90 PRECEDING AND CURRENT ROW` | past + itself + same-day claims filed later (RANGE peers) |
| `ROWS BETWEEN ... AND 1 PRECEDING` | counts rows, not days; meaningless for a day window |
| self-join on `claim_id < this.claim_id` and date in `[d-90, d]` | only claims filed earlier: **what serving can know** |

The point-in-time version written as SQL (useful in the report, and how a
warehouse team would fix it at the source):

```sql
SELECT c.claim_id,
       COUNT(p.claim_id) AS claims_in_last_90d
FROM claims c
LEFT JOIN claims p
  ON  p.policy_id = c.policy_id
  AND p.claim_id  < c.claim_id                                        -- filed before (ids are fixed-width, filing order)
  AND p.claim_date BETWEEN c.claim_date - INTERVAL '90' DAY AND c.claim_date
GROUP BY c.claim_id;
```

### How: A2, the definition in words

Our definition, in the box in `features.py`:

> For claim C on policy P: the number of **other** claims on P **filed before**
> C (smaller filing sequence) whose date is **between 0 and 90 days before**
> C's date, inclusive at both ends. C never counts itself. Same-day claims count
> only if they were filed before C. A policy with no earlier claims gets 0.

Reference wording: *"other claims on the policy, filed before this one, dated
within the 90 days up to and including its date"*. That is the same meaning.

**What each word rules out.** The report needs this, and it is the core
of the lab:

| Word | Rules out | Why that matters |
|---|---|---|
| **other** | the claim itself | the batch value is ≥ 1 for every row; a new claim is never in the history when it arrives |
| **filed before** | claims filed later, including same-day ones | the future; same date ≠ same knowledge, so the date alone cannot order them, the id can |
| **dated within … up to** (0 ≤ Δ) | claims filed earlier but **dated later** than C (e.g. a pre-authorised planned admission) | without it, a claim about a later event leaks into an earlier one |
| **and including its date** | nothing extra; it *admits* same-day earlier filings | a design choice; excluding same-day is also defensible, but changes the numbers |
| **90 days** (inclusive) | claims dated 91+ days earlier | the window is 91 calendar days including both ends; state it, because "90 days" is ambiguous |
| **no history → 0** | errors / NaN for new policies | the service must answer for brand-new policies too |

The implementation, in six lines of numpy:

```python
if policy_id not in history.by_policy:          # policy with no history → 0
    return 0
seqs, days = history.by_policy[policy_id]       # aligned arrays, sorted by filing order
this_seq = filing_seq(claim_id)                 # "CLM-1020746" → 1020746
this_day = _day(claim_date)                     # days since 2000-01-01
prior_mask = (seqs < this_seq) & (days <= this_day) & (days >= this_day - WINDOW_DAYS)
return int(np.count_nonzero(prior_mask))
```

- `seqs < this_seq`: **other** and **filed before**. Strict `<` excludes the
  claim itself.
- `days <= this_day`: **up to and including** its date (Δ ≥ 0).
- `days >= this_day - 90`: **within 90 days**, inclusive.
- Why numpy and not a pandas filter: this is called **once per request** at
  serving time. Indexing a pre-built per-policy array is O(claims on that
  policy), usually 1–5 elements. Filtering a 45k-row DataFrame per call would be
  O(n) and slow under load.
- `History` is built once (at service startup, or once in the pipeline) by
  `lexsort` on (policy, seq) and slicing into per-policy arrays.

### How: A3, the comparison (ours)

From `reports/lab11/compare.txt`:

| Measure | Ours | Reference |
|---|---|---|
| claims | 45,365 | — |
| batch ≠ online | **100.0%** | 100% |
| batch ≠ online + 1 (differ beyond the self-count) | **22.4%** | 22.4% |
| mean batch / online | **1.533 / 0.266** | 1.533 / 0.266 |
| rows where online > batch | **0** | 0 |

Our numbers match the reference exactly, so our definition is the same as the
reference's.

**Reading the numbers:**
- **100% differ** because the batch value always counts the claim itself and
  ours never does. That part alone would be a harmless constant +1.
- **22.4% differ by more than that +1.** About 10,200 claims (22.4% of 45,365) carry information
  the service could not have had: later claims (up to 90 days ahead), or
  same-day claims filed after them.
- **Means.** Take away the self-count and batch says 0.533 *other* claims on
  average. Online says 0.266. **Half of the "recent claims" the model learned
  from had not happened yet.**
- The crosstab: 27,445 claims have batch = 1 and online = 0 (only themselves).
  Every non-zero cell sits on or below the diagonal "online = batch − 1".

**A3 answer: why online can never exceed batch** (from the SQL, not the
numbers). Every claim our definition counts is on the same policy, dated
within the 90 days before C. That is inside the batch frame (`90 PRECEDING` is a
subset of `90 PRECEDING … 90 FOLLOWING`). The batch frame also contains C itself,
which ours never counts. So our set is a strict subset of the batch set, and
online ≤ batch − 1 < batch for every claim. A single row with online > batch
would mean a bug: a window reaching back further than 90 days, or claims from
another policy.

### In production
- **Point-in-time correctness** (also called "as-of correctness") is the first
  rule of feature engineering for anything that predicts an event. A feature
  for an event at time *t* may use only data that existed at *t*.
- Feature platforms (Feast, Tecton, Databricks / Vertex AI / SageMaker feature
  stores, Uber's Michelangelo, Airbnb's Zipline) all build training sets with
  **point-in-time joins**: for each labelled event, they join the feature values
  *as they were at that event's timestamp*, never the latest value.
- **Event time vs processing time.** Here filing order comes from the claim id
  because ids are assigned sequentially. In real distributed systems ids are
  often UUIDs or come from several shards and are **not** ordered. Then you
  need an explicit `filed_at` / ingestion timestamp, and you must decide what
  "before" means when two events share a timestamp.
- **Late-arriving data.** A claim can be dated in the past but entered days
  later. Point-in-time logic must use *when the system knew*, not *when it
  happened*. Our `seqs < this_seq` does exactly that.
- **Timezones.** The batch job runs at 01:30 IST. "Same day" and "90 days" must
  be computed in one agreed timezone in both systems, or skew comes back at
  every day boundary.
- **Reviewing a feature job**: good teams require a written definition (a data
  contract or feature spec) next to any SQL that produces a model feature, and
  the reviewer checks the code *against the sentence*, not just for syntax.

---

## Part B · The damage (B1–B3)

### What
Score the **same** Lab 8 model on the holdout twice:

| | `claims_in_last_90d` is | Meaning |
|---|---|---|
| **as evaluated** | the batch column | what our Lab 8 numbers and business case used |
| **as served** | our point-in-time value | what production will actually feed the model |

Do it at the **cost-optimal** threshold (B1) and at the **F1-optimal**
threshold (B2), then explain why the damage differs (B3).

### Why
- **Offline evaluation cannot see skew.** Lab 8's holdout was taken from the
  same table as the training data, so the holdout also used the batch column.
  Training and evaluation agreed with each other and both disagreed with
  production. The only way to see it offline is to **construct the serving
  value and re-score**, which is what `--damage` does.
- **The threshold decides what errors cost** (T5 §5). The same drop in ranking
  quality can be nearly free or very expensive, depending on how many claims
  the model is trusted to decide alone.

### How: what `skew_report.py --damage` computes
1. Loads `artifacts/lab08/model.joblib` (trained on the batch column) and our
   Lab 8 `prep()`.
2. Takes the holdout months 12–13 (3,796 claims).
3. `p_eval` = model scored with `claims_in_last_90d = batch`; `p_serv` = scored
   with our point-in-time value. Every other feature is identical.
4. At threshold *t*: **auto-approve** if `p < t`, else **send to review**.
5. Cost per claim = (₹ of bad claims auto-approved + ₹500 × reviews) / n.
6. Annualised: Δ₹/claim × 2,000 claims/day × 365.

### Our results

From `reports/lab11/damage_cost_opt.txt` and `damage_second_threshold.txt`:

| | **B1: t = 0.014 (our cost-optimal)** | | **B2: t = 0.225** | |
|---|---|---|---|---|
| | as evaluated | as served | as evaluated | as served |
| AUC | 0.9224 | **0.8984** | 0.9224 | **0.8984** |
| automation | 2.4% | 2.6% | 84.3% | 86.8% |
| reject recall | 0.998 | 0.997 | 0.735 | **0.620** |
| bad claims paid | 1 | 2 | 167 | **240** |
| ₹ / claim | ₹494 | ₹511 | ₹4,173 | **₹6,258** |
| decisions that change | 13 of 3,796 | | 100 of 3,796 | |
| annual cost of the skew | **+₹1.22 crore** | | **+₹152.20 crore** | |

(Reference, for comparison: AUC 0.9218 → 0.9025; ₹466 → ₹482 at 0.018;
₹3,771 → ₹6,059 at 0.225. Our AUC drop is larger, 0.024 vs 0.019.)

> **Resolved.** The README asks for **our** F1-optimal threshold, which is
> **0.194** in our `operating_point.json`, but B2 was first run at the reference's
> 0.225. We re-ran it at 0.194 **before** retraining
> (`reports/lab11/damage_f1_optimal_0194.txt`):
>
> | t = 0.194 | as evaluated | as served |
> |---|---|---|
> | AUC | 0.9224 | 0.8984 |
> | automation | 83.4% | 86.0% |
> | reject recall | 0.764 | **0.645** |
> | bad claims paid | 149 | **224** |
> | ₹ / claim | ₹3,722 | **₹5,783** |
> | decisions that change | 102 of 3,796 | |
> | annual cost of the skew | **+₹150.43 crore** | |
>
> Same shape as at 0.225. Note also: at the cost-optimal 0.014, **as served (₹511)
> is worse than reviewing everything (₹500)**. Deployed, the Lab 8 model would have
> lost money against having no model.

### How: B3, why the damage is so different (three sentences)

> At the cost-optimal threshold the model sends about 97% of claims to review,
> so a worse ranking hardly matters: a reviewer sees nearly every claim anyway,
> and only 13 decisions change. At the F1-optimal threshold the model
> auto-approves about 85% of claims, so the ranking alone decides which bad
> claims get paid without anyone looking, and 100 decisions change, mostly
> bad claims slipping through (167 → 240). The skew's cost is not a property of
> the feature; it is the feature **multiplied by how much the business trusts
> the model**, and any team that later moves the threshold to automate more
> walks straight into the larger number.

### A deeper point: the skew is biased, not random
Look at automation: it goes **up** as served (2.4 → 2.6%, 84.3 → 86.8%).
The served feature is systematically **smaller** (0.266 vs 1.533). The model
learned "more recent claims → more likely rejected", so smaller values push
`p_reject` down, and more claims fall below the threshold and are
auto-approved. **The skew makes the model systematically over-trusting**, which
is the expensive direction for an insurer. Random noise would hurt AUC. A
one-directional shift also moves the operating point.

### Discussion questions (OVERVIEW)
- *"At the cost-optimal threshold the skew barely moved the cost. Did it not
  matter?"* It mattered: AUC fell by 0.024, and it is waiting for the day
  someone raises the threshold. Who it hurts first: honest policyholders are
  not hurt (they get reviewed); the insurer pays bad claims; and later, the team
  that raises automation trusting the Lab 8 numbers.

### In production
- **Measure the "served" model, not the "trained" model.** Industry practice:
  **log the exact feature vector the service used** for every prediction, and
  build future training sets from those logs ("log and train", in Google's
  *Rules of ML* #29: the best way to train like you serve is to save the features
  used at serving time).
- **Skew detection.** Tools such as TensorFlow Data Validation, Evidently, WhyLabs
  and Arize compare the distribution of each feature in training with what the
  service sees live (statistical distance, PSI, Jensen–Shannon), and alert when
  they diverge. A mean of 1.533 vs 0.266 would trigger any of them on day one.
- **Shadow deployment.** Before a model makes real decisions, it runs in
  *shadow*: it receives live traffic, its predictions are logged but not used,
  and they are compared with the offline predictions for the same events. This
  is the production version of `--damage`.
- **Report damage in money, at the deployed policy.** AUC is for data
  scientists; the business sees ₹/claim and ₹/year at the threshold actually
  in use, and sensitivity at nearby thresholds.

---

## Part C · One definition (C1–C4)

### What
- **C1.** Add a `features` DVC stage that runs `build_features.py` (which calls
  `features.py`), point `labs/lab08/params.yaml`'s `data.path` at its output, and
  make `train` depend on it. `dvc repro` then runs
  `features → train → operating_point → bundle`.
- **C2.** Report the retrained model's AUC and new operating-point table.
- **C3.** `bootstrap.py`: 95% interval on ₹/claim at the new cost-optimal
  threshold. Does the model still beat "review everything" (₹500)?
- **C4.** Restate the Lab 8 business case honestly, in two sentences.

### Why
- The model must be **trained on the same meaning it will be served**. Measuring
  the skew (Part B) is not fixing it.
- **One piece of code, two call sites.** The fix is not "write the serving code
  carefully so it matches the SQL". It is to have *only one* definition, imported
  by both sides, so it cannot drift:

  ```
  features.py ──► build_features.py ──► claims_features.parquet ──► train ──► model
       └────────► app.py (per request) ──► same feature at serving time
  ```

- Making `features.py` a **DVC dependency of `train`** means that changing the
  definition automatically invalidates the model. You cannot change the meaning
  of a feature without retraining on it. That is the reproducibility idea from
  T5 §2–3: the pipeline is a declaration of what depends on what.

### How: C1, the pipeline change
In `dvc.yaml`, **above** `train`:

```yaml
  features:
    cmd: python labs/lab11/build_features.py
    deps:
      - data/claims/claims.parquet
      - labs/lab11/features.py
      - labs/lab11/build_features.py
    outs:
      - artifacts/features/claims_features.parquet   # training table, with the point-in-time column
      - artifacts/features/history.parquet           # claim_id, policy_id, claim_date only: what the service needs
```

In the `train` stage `deps`: replace `data/claims/claims.parquet` with
`artifacts/features/claims_features.parquet`, and add `labs/lab11/features.py`.
In `labs/lab08/params.yaml`: `data.path: artifacts/features/claims_features.parquet`,
and a new `run_name` (e.g. `point-in-time-v2`).

What `build_features.py` does, and **deliberately does not** do:
- reads the raw claims, builds a `History` from `(claim_id, policy_id,
  claim_date)` and calls `add_point_in_time_features()`, which applies **our**
  function to every claim;
- keeps the batch value as `claims_in_last_90d_batch` (for comparison and
  audits; it is **not** in the model's feature list, so it cannot leak);
- writes the history file the service will mount;
- contains **no feature logic itself**. If it did, there would be two
  definitions again.

`dvc dag` should show:

```
data/claims/claims.parquet ─► features ─► train ─► operating_point ─► bundle
                                  └──────────────────────────────► (history.parquet → service volume)
```

Also note: the `operating_point` stage still lists `data/claims/claims.parquet`
as a dependency. That is fine, because it only needs labels and amounts, which
do not change.

### How: C2, retrain and the new operating point
```bash
dvc repro
grep -E "auc|n_iter|finger" artifacts/lab08/metrics.json
python labs/lab08/operating_point.py | tee reports/lab11/operating_point_v2.txt
```

**Ours** (`reports/lab11/operating_point_v2.txt`): AUC **0.9138**, n_iter 58;
cost-optimal threshold 0.017 → **₹492/claim, 6.4% automated, 2 bad claims paid**;
F1-optimal 0.177 → ₹3,673, 83.5% automated; bundle `model_version`
`claims-triage-f923f55e2a0d` (was `…5e8ad77559b8`). Reference: AUC 0.9162,
₹498/claim, 6.6%.

Read the three AUCs together. They answer three different questions:

| Model | Feature at train | Feature at score | AUC (ours / ref) | Question it answers |
|---|---|---|---|---|
| Lab 8, as evaluated | batch | batch | 0.9224 / 0.9218 | "how good is it?" (a model that will never run) |
| Lab 8, as served | batch | point-in-time | 0.8984 / 0.9025 | "how good is what we would have deployed?" |
| Lab 11 retrained | point-in-time | point-in-time | 0.9138 / 0.9162 | "how good is the honest model?" |

The retrained model sits **between** the other two. It recovers most of the
serving loss (it learned what the honest feature means), but not up to the
evaluated number, because part of that number came from **seeing the future**
(future claims on a policy are correlated with the current claim being
suspicious). That difference was never real.

### How: C3, the bootstrap
```bash
python labs/lab11/bootstrap.py | tee reports/lab11/bootstrap.txt
```
What it does:
- takes the new holdout predictions, **fixes** the cost-optimal threshold;
- draws 1,000 resamples of the 3,796 holdout claims, with replacement (fixed seed
  `20261005`, so it is reproducible);
- recomputes ₹/claim on each and reports the 2.5th–97.5th percentile interval
  and the share of resamples where the model beats ₹500 (review everything).

**Why the threshold is fixed and not re-chosen per resample:** in production we
deploy *one* threshold chosen once. Re-optimising it on each resample would pick
the best threshold for each lucky sample and make the model look more certain
than it is (an optimistic, selection-biased interval).

**Why the interval is so wide** (ours: **₹466–528**, beats ₹500 in **68.0%** of
resamples; reference ₹465–550, 59.5%): at the honest cost-optimal threshold the model auto-approves only
6.4% of claims (ours) and pays **2** bad claims on the holdout. Its entire margin over
"review everything" rests on two events. Whether a resample contains 0, 2 or 5
of those claims swings the cost by tens of rupees. **Two events cannot
establish a saving.**

### How: C4, the restated business case (ours, in `reports/lab11/report.md`)
> Lab 8 reported a cost-optimal model at ₹494 a claim, but that figure was computed
> on a feature that saw the future; as it would have been served, the same model
> cost ₹511, worse than reviewing everything. The honest retrained model costs ₹492
> a claim (95% interval ₹466–528) and beats reviewing everything in only 68% of
> resamples, so **we cannot claim it saves money**; its defensible use today is
> to order the review queue, not to automate approvals.

This is the "honest negative result" the rubric gives full marks for. Do not
soften it.

### Discussion question (OVERVIEW)
*"The model beats review-everything in only ~60% of resamples. Should Aurora
deploy it?"* Not as an auto-approver on this evidence. What would change the
answer: more holdout data (more bad-claim events), a shadow run on live traffic,
a cheaper review cost, using the score to **order** the review queue (value
without automation risk), or adding features that genuinely separate bad
claims.

### In production
- **Feature store = one definition, two stores.** Production feature platforms
  keep an **offline store** (warehouse tables, for building training sets with
  point-in-time joins) and an **online store** (Redis, DynamoDB, Cassandra, Bigtable,
  for millisecond lookups at serving time). One feature definition, written
  once, **materialises into both**. CONCEPTS says it directly: at our scale, *a
  Python module imported twice is the whole feature store*.
- **Feature definitions are versioned.** Changing a definition creates a new
  feature version (`claims_in_last_90d:v2`). Models record which version they
  were trained on, and serving refuses a mismatch.
- **Pipelines as DAGs.** DVC here; Airflow, Dagster, Kubeflow, Vertex AI Pipelines,
  SageMaker Pipelines in industry. Same idea: declared dependencies, so a change
  upstream re-runs everything downstream, and nothing stale survives.
- **Uncertainty is part of the result.** Mature teams report intervals
  (bootstrap or analytical), require a minimum number of events before claiming
  an effect, and confirm offline wins with an **online A/B test or
  champion/challenger** rollout before declaring savings to the business.
- **Honest restatements happen.** When a leak is found, the right move is a
  written correction to the original business case, not a quiet retrain. It
  protects the team's credibility for the next model.

---

## Part D · The v2 service and the guards (D1–D5)

### What
- **D1.** `labs/lab11/app.py` (from Lab 9's): the client now sends `policy_id` and
  `claim_date` and must **not** send `claims_in_last_90d`. The service computes
  it with `features.claims_in_last_90d`. `test_contract_v2.py`: 18/18 in-process.
- **D2.** `Dockerfile` + allowlist `.dockerignore`. The claims history is **not**
  in the image. If the container crashes at start, read the logs and explain why
  in-process tests could not catch it.
- **D3.** Contract v2 against the running container: 18/18.
- **D4.** Four guard tests in `test_no_skew.py`: 4/4.
- **D5.** Break it twice on purpose, show which guard catches each, put it back.

### Why
Part C made training honest. Part D makes **serving** use the same code, from
data it receives at run time, and makes it **impossible to split the two again
without a test going red**. Lab 12 runs these tests in CI on every change, and
Lab 13 monitors the model in production. Neither means anything if training and
serving disagree.

### How: D1, the service changes

| Lab 9 | Lab 11 v2 | Why |
|---|---|---|
| client sends `claims_in_last_90d` | client sends `policy_id` (`^AUR-\d{7}$`) and `claim_date` (`date`); sending `claims_in_last_90d` is **refused with 422** | the client's number cannot be trusted or verified; the service must own the definition |
| `claim_id` any string | `^CLM-\d{7}$` | filing order is read from the id |
| model loads at startup | model **and** history load at startup (`HISTORY_PATH`, default `/data/history.parquet`) | build the per-policy index once, not per request |
| `to_frame()` uses the request as sent | `to_frame()` adds `claims_in_last_90d = features.claims_in_last_90d(history, …)` | **imported, never copied** |
| `/ready` reports the model | `/ready` also reports the history (e.g. number of policies) | a service with a model but no history is not ready |

Implementation notes:
- Import with `sys.path.insert(0, str(Path(__file__).resolve().parent))` then
  `import features as F`, so it works both in the repo and in `/app` in the image.
- Refusing the old field: Pydantic `model_config = ConfigDict(extra="forbid")`
  makes any unknown field, including `claims_in_last_90d`, a 422.
- `claim_date: date` (not `str`) so `2025-02-30` fails validation with a 422,
  not a crash inside `_day()` with a 500.
- **422 vs 500** (the contract's rule): 422 means "your fault, fix the request";
  500 means "our fault, retry". Getting it backwards turns every malformed
  request into a retry storm.

The three new contract tests: client-side `claims_in_last_90d` refused;
malformed `policy_id` refused; impossible date refused. The other 15 are Lab 9's
promise, unchanged.

### How: D2–D3, the image, and data on a volume

**Dockerfile differences from Lab 9:** copy `labs/lab11/app.py` **and**
`labs/lab11/features.py`; `ENV HISTORY_PATH=/data/history.parquet`; the
`.dockerignore` allowlist does **not** admit `artifacts/features/`. Still
non-root, with a `HEALTHCHECK`, and only the base dependencies installed
(`--no-default-groups`).

**Why the history must not be baked in:**
1. It is **customer data**. Lab 9 showed what `COPY . .` did with the claims
   file: it shipped inside an artefact anyone with the image can extract.
2. It **goes stale**. Every new claim changes it; you would rebuild the image to
   update data.
3. Images are code + model. Data arrives at run time.

**The volume dance** (RUNSHEET 4.3–4.4):
```bash
docker volume create claims-history
docker create --name loader -v claims-history:/data claims:lab11
docker cp artifacts/features/history.parquet loader:/data/history.parquet
docker rm loader
docker run -d --name claims -p 18001:8000 -v claims-history:/data:ro claims:lab11
timeout 30 bash -c 'until curl -sf http://host.docker.internal:18001/ready; do sleep 0.5; done'
```
- **Why a named volume plus `docker cp`, not a bind mount `-v ./artifacts:/data`?**
  Our `docker` commands run *inside* the course container but are executed by
  the **laptop's** Docker engine. A bind-mount path is resolved on the laptop,
  where `/workspace/...` does not exist. A named volume involves no host path,
  so it works the same on Windows, macOS and Linux.
- `:ro` makes it read-only: the service has no reason to write history.
- `timeout 30`: **every wait needs a deadline**. A loop polling `/ready` on a
  crashed container polls forever (the reference lost six minutes to this).
- Proof the image holds no history: `docker run --rm --entrypoint sh claims:lab11 -c "ls /data"`
  shows nothing (or "no such file").
- Name things recognisably (`claims-history`, `claims`), use ports 18000–18099,
  and remove them after (`docker rm -f claims`; `docker volume rm claims-history`).

**Why a container can crash while in-process tests pass.** The course container
installs **every** dependency group (train, versioning, dev, agents). The service
image installs **only** `[project] dependencies`. Reading parquet needs
`pyarrow`. If `pyarrow` lives in the `train` group, in-process tests pass, because
the course container has it, and the image crashes at start with
`Unable to find a usable engine; tried using: 'pyarrow'`. In-process tests run in
the *dev* environment, so they prove nothing about imports in the *serving*
environment.

**Our situation:** `pyarrow==25.0.1` is **already in the base `dependencies`**
in `pyproject.toml` (moved in Lab 10), so our v2 image should start. The report
must still explain why it *would* have crashed before Lab 10, and why the
in-process tests could not have told us.

### How: D4, the four guards
Each guard catches a **different** way the skew comes back:

| Test | Catches | How to write it |
|---|---|---|
| `test_service_uses_the_shared_definition` | someone re-implements the counting inside `app.py` | assert the service's function **is** the same object: `app_module.F.claims_in_last_90d is F.claims_in_last_90d` (or whatever name `app.py` imports it under); optionally also check that `app.py`'s source defines no function containing "90" logic |
| `test_training_features_equal_online_features` | the training table was built some other way (another script, an old SQL column) | sample ≥ 1,000 rows of `table` with a fixed seed; for each, recompute `F.claims_in_last_90d(history, policy_id, claim_id, claim_date)` and assert equality with `table["claims_in_last_90d"]` |
| `test_definition_never_sees_the_future` | a centred or forward window creeping into `features.py` | for a sample of claims (include policies with several claims): build a `History` from **only the claims with filing_seq ≤ this claim's**, recompute, and assert it equals the value from the full history. This is CONCEPTS' test, literally: *delete everything after the event, recompute, nothing may change* |
| `test_service_reproduces_the_pipeline` | end to end: service and pipeline disagree about the same claims | take real holdout claims (≥ 60), send them to `/predict` via `TestClient(app_module.app)`, and compare `p_reject` with `artifacts/lab08/predictions.parquet`, **rounded to 6 dp** (the precision the service returns) |

Run:
```bash
MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
    pytest -q labs/lab11/test_no_skew.py | tee reports/lab11/guards.txt
```

### How: D5, the red demos (a guard is proven only by failing)

**Red 1: training goes back to the batch column.** Set `data.path` back to
`data/claims/claims.parquet`, `dvc repro`, rerun the guards.
- **Fails:** `test_service_reproduces_the_pipeline`. The model and
  `predictions.parquet` now come from the batch column; the service computes the
  point-in-time value, so `p_reject` disagrees.
- **Still passes:** the other three. The feature table is still built by
  `features.py` (so training == online holds for the *table*), the definition
  still looks only backwards, and the service still imports the shared function.
  Only the end-to-end test notices that the model was not trained on that table.

**Red 2: the window becomes centred** (count other claims ±90 days in
`features.py`). `dvc repro`, rerun.
- **Fails:** `test_definition_never_sees_the_future`. Deleting later claims
  changes the value.
- **Still passes, and this is the README's question:**
  `test_training_features_equal_online_features` and the end-to-end test.
  **Both sides use the same (wrong) definition, so they agree.** Consistency is
  not correctness. Also, our test history is a full offline snapshot that
  *contains* the future, so the service can compute the centred value too. In
  real production the future would not be in the history, and the skew would
  silently return. Only the no-future test catches that.

Reference: each red fails **exactly one** guard. Save both runs in
`reports/lab11/red_demos.txt`, then **put both back**, `dvc repro`, confirm 4/4.

### What we did in Part D (our numbers)
| Step | Result | Evidence |
|---|---|---|
| D1 contract v2, in-process | **18 / 18** | `contract_v2_inprocess.txt` |
| D2 image | built from base deps only; **started first time** (pyarrow already in `[project] dependencies` since Lab 10); `/ready` → 19,929 policies, model `f923f55e2a0d` | — |
| D3 contract v2, vs container | **18 / 18** | `contract_v2_container.txt` |
| history not in image | bare image: `/data` *No such file or directory*; running: named volume `claims-history-lab11` → `/data`, `rw=false` | `contract_v2_container.txt` |
| D4 guards | **4 / 4** | `guards.txt` |
| D5 Red 1 (batch column) | only end-to-end fails: **75 / 300** claims disagree | `red_demos.txt` |
| D5 Red 2 (centred window) | only no-future fails: **147 / 500** values change | `red_demos.txt` |
| restored | `dvc status` clean, 4/4, bundle `f923f55e2a0d` | `red_demos.txt` |

Deviations from the runsheet: port **18003** and names `claims-lab11` /
`claims-history-lab11`, because an exited Lab 9 container named `claims` still
holds port 18001 (we did not touch it). All Lab 11 Docker resources were removed
after the run; the Dockerfile header has the commands to recreate them.

**Surprise from Red 2.** The centred-window model's fingerprint is `5e8ad77559b8`,
**bit-identical to our Lab 8 model**. Centred-without-self equals batch − 1 on all
45,365 rows (verified), and gradient-boosted trees do not change under a
constant shift of a feature. The Lab 8 model *was* a centred-window model.

### Discussion question (OVERVIEW)
*"Your end-to-end test compares service with pipeline on 60 claims. What could
still get past it?"* Skew on rare cases not in the sample (brand-new policies,
policies with many same-day claims, boundary at exactly day 90); a **stale
history** in production (the service's snapshot lags the warehouse); timezone
differences; other features computed differently by the client (the guards only
cover this one feature); and preprocessing differences that change `p_reject`
below the 6th decimal but flip a decision at the threshold.

### In production
- **History is a service or store, not a file.** A file loaded at startup is a
  snapshot that goes stale with every new claim. In production the service
  queries an **online feature store** or a database at request time, or
  consumes a **stream** (Kafka/Kinesis) that keeps per-policy counts up to date
  (Flink, Spark Structured Streaming). Freshness lag becomes an SLO
  ("features are at most N seconds behind").
- **Race conditions.** If two claims on the same policy arrive at the same
  moment, does each see the other? The point-in-time rule ("filed before") must
  be enforced by the store, typically by event sequence numbers.
- **Data on volumes / mounts.** On Kubernetes, data reaches pods via
  PersistentVolumeClaims, init containers that download from object storage
  (S3/GCS), or a sidecar. Secrets and data are **never** in the image. Images are
  scanned for accidental data and secrets in CI (e.g. Trivy, gitleaks).
- **Serving vs dev dependencies.** Production images install only runtime
  dependencies (multi-stage builds, distroless/slim bases), and CI **builds and
  starts the real image** and runs smoke tests against it. In-process tests are
  never the last check.
- **Guards in CI.** These four tests become a CI gate (Lab 12): a pull request
  that splits the definition cannot merge. Industry also adds **runtime**
  guards: periodic jobs that recompute features offline for yesterday's live
  requests and compare with the logged served values (online/offline
  consistency checks), with alerts on mismatch.
- **Mutation testing** is the formal name for "break it on purpose and watch the
  test fail". Tools like `mutmut` automate it; D5 does it by hand for the two
  breakages that matter most.
- **Health and readiness.** `/ready` reporting both model and history is the
  Kubernetes readiness-probe pattern: traffic is routed only to pods whose
  dependencies are loaded.

---

## Stretch (optional)

1. **Performance regression.** Run `load.py` against the v2 image and the Lab 9
   image back to back, in one sitting (same machine state). The v2 service does
   more work per request (history lookup, date parsing, extra validation), and
   its dependencies changed. The reference found two separate causes. Measure
   p50/p95/p99, not the mean, and find the cause before fixing it.
2. **A second history feature** (`claims_in_last_365d`): add it **through
   `features.py`** (same History, different window), retrain, and show the guards
   still hold. That is the scaling test of "one definition".
3. **Point-in-time audit** of the other features in `params.yaml`. Candidates
   worth arguing: `policy_tenure_months` (at claim time, or at extract time?),
   `documents_complete` and `notified_on_time` (known at filing, or updated
   later during assessment?), `claim_to_si_ratio` (sum insured at claim time vs
   after a renewal). Pick one and bring evidence.

---

## Deliverables checklist (with our status)

| Deliverable | Status |
|---|---|
| `features.py` with the definition in words + implementation | ✅ |
| `compare.txt`, `damage_cost_opt.txt` | ✅ |
| `damage_second_threshold.txt` (0.225) + `damage_f1_optimal_0194.txt` (ours) | ✅ |
| `dvc.yaml` `features` stage, `dvc.lock`, `params.yaml` | ✅ (uncommitted) |
| `operating_point_v2.txt`, `bootstrap.txt` | ✅ |
| `app.py`, `Dockerfile`, `Dockerfile.dockerignore` | ✅ |
| `contract_v2_inprocess.txt`, `contract_v2_container.txt` | ✅ 18/18 both |
| `test_no_skew.py` (4 tests), `guards.txt`, `red_demos.txt` | ✅ |
| `agent_log.md` | ✅ rows 1–8 (times/tokens not recorded) |
| `report.md` (≤ 3 pages) | ✅ draft, team to review |
| `CONTRIBUTIONS.md` | ❌ must be written and signed by all three |
| `git tag lab11 && git push --tags` | ❌ |

---

## The thread through all four parts

| Part | The lesson | The industry name |
|---|---|---|
| A | a column's name is not its specification; read the job that made it | point-in-time correctness, data contracts |
| B | offline metrics describe the model you trained, not the one you serve; damage depends on the threshold | training–serving skew, shadow evaluation |
| C | one definition, imported by both sides, as a pipeline dependency; report the honest number with its uncertainty | feature store, reproducible pipelines, bootstrap CIs |
| D | the service computes from data given at run time; a test you have never seen fail is a hope, not a guard | online store, data/image separation, CI gates, mutation testing |

> **One feature, one definition, one place in the code, and a test that proves it.**
