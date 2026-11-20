# Lab 11 from scratch, and what AUC really means

Two parts:

1. **The story**: what went wrong in Lab 11, told from the beginning with one
   example claim.
2. **AUC**: what the number actually means, how it is calculated, and why it
   behaved the way it did in Labs 11 and 12.

Every number here is our team's own measurement, from `reports/lab11/`
(and, for one example, `reports/lab12/red_builds.md`).

## Lab 11 in one paragraph
Aurora's triage model scores each insurance claim and auto-approves the
low-risk ones; reviewing every claim by hand costs ₹500. One of its inputs,
`claims_in_last_90d`, came from a nightly SQL job whose window counted claims
90 days **before and after** each claim, plus the claim itself, so the training
data **looked into the future** (average 1.533 against an honest 0.266).
Because the Lab 8 evaluation used the same leaked column, it looked excellent
(AUC 0.9224) and no offline check could see the problem. In production the
service can only count claims filed **before** the current one. Fed that honest
value, the same model ranked worse (AUC 0.8984) and scored claims as less risky,
so more bad claims slipped under the threshold: at threshold 0.194, bad claims
paid rose from 149 to 224 (about +₹150 crore a year), and even at the cautious
threshold 0.014 the model cost ₹511 a claim, more than reviewing everything.
**Part A** found the cause by reading the SQL and wrote an honest definition;
**Part B** priced the damage at two thresholds. **Part C** put that one
definition in `features.py`, used it in both the training pipeline and the
service, and retrained (AUC 0.9138, ₹492 a claim, beating review-everything in
only 68% of resamples, so no saving can be claimed). **Part D** built the v2
service that computes the feature itself from history mounted at run time
(contract 18/18, in-process and in the container), and added four tests that
go red if the skew ever returns, each proven by breaking it on purpose. The
lesson: **one feature, one definition, one place in the code, and a test that
proves it.**

---

# Part 1 · The story

## 1. The business
Aurora is an insurance company. Every claim it receives goes one of two ways:

| Route | Cost | Risk |
|---|---|---|
| **Review** by a person | ₹500 per claim | none: a reviewer catches a bad claim |
| **Auto-approve** | free | if the claim was bad, Aurora pays it in full |

We built a model that gives each claim a **risk score** (`p_reject`, the
probability it should be rejected). The rule is:

> score **below** the threshold → auto-approve · score **at or above** → review

Reviewing *everything* costs exactly **₹500 a claim**. The model is worth having
only if it beats that.

## 2. One of the model's inputs
One feature is `claims_in_last_90d`: how many claims this policy made recently.
The idea is sensible, because a policy that claims again and again is more
suspicious.

## 3. Where the training data came from
A nightly SQL job (`batch_job.sql`) computed that column:

```sql
COUNT(*) OVER (PARTITION BY policy_id ORDER BY claim_date
               RANGE BETWEEN INTERVAL '90' DAY PRECEDING
                         AND INTERVAL '90' DAY FOLLOWING)
```

The name says "last 90 days". The SQL actually counts:
- the claims in the 90 days **before**, **and**
- the claims in the 90 days **after**, **and**
- **the claim itself**.

**Example.** Ravi's policy has three claims: 1 Jan, 1 Feb and 1 Mar. Look at the
**1 Jan** claim:

| | Counts | Value |
|---|---|---|
| The SQL (training data) | itself + 1 Feb + 1 Mar | **3** |
| Honest (what was knowable on 1 Jan) | nothing filed before it | **0** |

On 1 January nobody could know that February and March would happen. **The
training data looked into the future.**

Across all 45,365 claims (`compare.txt`):
- the two versions differ on **100%** of claims (the SQL always counts the claim
  itself);
- the average is **1.533** (SQL) against **0.266** (honest). Take away the
  self-count and the SQL still says 0.533 *other* claims: **half of the "recent
  claims" the model learned from had not happened yet**.

## 4. Training
The model learned from these numbers that "a high count means risky". Part of
that pattern was real. Part of it existed only because the column could see the
future (a policy about to file more claims looks suspicious *now*).

## 5. The Lab 8 evaluation looked great, and could not have seen it
We tested the model on held-out claims (months 12–13, 3,796 claims). But the
test data came from **the same SQL job**, so it saw the future too. Training and
testing cheated in the same way, so they agreed with each other:

> AUC **0.9224**, and a business case at **₹494 a claim**.

**No offline number could reveal the problem**, because every offline number
used the same leaked column. This is what makes training–serving skew
dangerous: it is invisible to every check that uses only the training data.

## 6. Production
From next month the claims system stops sending the number. The service must
compute it itself, **at the moment the claim arrives**, from the claims already
filed. At that moment the future does not exist, so the service gets the
**honest** value.

For Ravi's 1 January claim the model was used to seeing **3**. Now it sees **0**.

That is **training–serving skew**: same feature name, same type, different
meaning in training and in production.

## 7. What goes wrong (Part B)
The model now sees smaller counts than it was trained on, so it believes claims
are **less risky** than it would have during training:

```
honest feature is smaller → risk scores go DOWN → more claims fall below the
fixed threshold → more claims are auto-approved → some of them are bad → Aurora pays
```

Measured by scoring the **same** Lab 8 model twice, with the leaked column
("as evaluated") and the honest one ("as served"):

| Threshold | AUC | Auto-approved | Bad claims paid | ₹ per claim | Decisions changed | Per year (2,000 claims/day) |
|---|---|---|---|---|---|---|
| **0.014** (cost-optimal) | 0.9224 → 0.8984 | 2.4% → 2.6% | 1 → 2 | ₹494 → **₹511** | 13 of 3,796 | +₹1.22 crore |
| **0.194** (F1-optimal) | 0.9224 → 0.8984 | 83.4% → 86.0% | 149 → **224** | ₹3,722 → **₹5,783** | 102 of 3,796 | **+₹150 crore** |

Two things to notice:

- **It is not "most claims get through".** About 100 decisions in 3,800 flipped,
  but they flipped in the expensive direction: 75 more bad claims paid at 0.194.
- **The same skew costs very different amounts at the two thresholds.**
  - **At 0.014** the model sends ~97% of claims to review, so a reviewer catches
    almost everything anyway.
  - **At 0.194** it auto-approves ~85%, so its worse scores directly decide which
    bad claims get paid.

  The cost of the skew is *the feature error × how much the business trusts the
  model*.

One more uncomfortable fact: at 0.014 the model *as served* costs **₹511**, which
is **more than reviewing everything (₹500)**. Deployed as it was, the Lab 8 model
would have lost money compared with having no model at all.

## 8. The fix (Part C)
1. **One definition**, written once in `features.py`:
   > *the number of other claims on the policy, filed before this one, dated
   > within the 90 days up to and including its date*
2. **Used in both places**: the training pipeline (`build_features.py`, a DVC
   stage that `train` depends on) and the service (`app.py`) import the same
   function, so they cannot drift apart.
3. **Retrain** on the honest feature: AUC **0.9138**. That's lower than 0.9224, but it
   is real: the gap was the future leaking in.
4. **Restate the business case honestly**: ₹492 a claim (95% interval ₹466–528),
   beating "review everything" in only **68%** of bootstrap resamples. We cannot
   claim the model saves money.

## 9. Making sure it never comes back (Part D)
- The service computes the feature by **calling `features.py`**, never a copy.
- Four tests fail if:
  - someone re-implements the feature in the service,
  - the training table stops matching the function,
  - the definition starts looking into the future,
  - or the running service and the pipeline disagree.
- We **broke it on purpose twice** and watched the right test go red each time:
  - training back on the leaked column → the end-to-end test failed;
  - a centred window → the no-future test failed.

## The story in one sentence
> The model was trained on data that peeked into the future; production cannot
> peek, so the model was worse in real use than every offline number said. The
> fix is one shared, honest definition, a retrain, and tests that guard it.

---

# Part 2 · What AUC really means

## The meaning in one line
> **AUC is the probability that a randomly chosen bad claim gets a higher risk
> score than a randomly chosen good claim.**

AUC only asks whether the model **puts claims in the right order**. It never
looks at a threshold.

| AUC | Meaning |
|---|---|
| 1.0 | every bad claim scores above every good claim: perfect ordering |
| 0.5 | random ordering: a coin flip |
| < 0.5 | worse than random: the scores are upside down |
| **0.9224** | in 92.24% of (bad, good) pairs, the bad claim scored higher |

## How it is calculated: a tiny example
Four claims ("bad" means it should have been rejected, `y = 1`):

| Claim | Truth | Score |
|---|---|---|
| A | bad | 0.80 |
| B | bad | 0.30 |
| C | good | 0.40 |
| D | good | 0.10 |

### Way 1: count the pairs
Compare every bad claim with every good claim (2 × 2 = 4 pairs):

| Pair | Bad scored higher? |
|---|---|
| A vs C | 0.80 > 0.40 ✅ |
| A vs D | 0.80 > 0.10 ✅ |
| B vs C | 0.30 < 0.40 ❌ |
| B vs D | 0.30 > 0.10 ✅ |

3 of 4 correct, so **AUC = 0.75**. A tie counts as half a pair.

### Way 2: the area under the ROC curve (where the name comes from)
Slide the threshold from the top score down to the bottom. "Flag" means the
claim is sent to review (score ≥ threshold). At each step, record:

- **TPR** (true positive rate, also called recall) = share of **bad** claims flagged
- **FPR** (false positive rate) = share of **good** claims flagged

| Threshold | Flagged | TPR | FPR |
|---|---|---|---|
| above 0.80 | none | 0.0 | 0.0 |
| 0.80 | A | 0.5 | 0.0 |
| 0.40 | A, C | 0.5 | 0.5 |
| 0.30 | A, C, B | 1.0 | 0.5 |
| 0.10 | all | 1.0 | 1.0 |

Plot TPR (up) against FPR (across):

```
TPR
1.0 |         ●───────●
    |         │
0.5 ●─────────●
    |
0.0 ●
    └─────────┴───────┴── FPR
    0        0.5     1.0
```

Area under it: (0.5 wide × 0.5 high) + (0.5 wide × 1.0 high) = 0.25 + 0.5 =
**0.75**. That is the same number as counting pairs. The two descriptions are
mathematically identical.

### Way 3: ranks (how it is computed fast)
Sort all scores from low to high and give them ranks: D = 1, B = 2, C = 3,
A = 4. Add the ranks of the bad claims: R = 4 + 2 = 6. Then:

```
AUC = (R − n_bad × (n_bad + 1) / 2) / (n_bad × n_good)
    = (6 − 2 × 3 / 2) / (2 × 2) = (6 − 3) / 4 = 0.75
```

This is the Mann–Whitney U statistic, scaled to 0–1. It needs one sort instead
of comparing millions of pairs.

### In our code
`skew_report.py` simply calls scikit-learn:

```python
from sklearn.metrics import roc_auc_score
roc_auc_score(y, p)          # y: 1 = rejected, 0 = approved;  p: the model's p_reject
```

Check the toy example yourself:
`roc_auc_score([1, 1, 0, 0], [0.80, 0.30, 0.40, 0.10])` → `0.75`.

## AUC on our holdout
- 3,796 claims, reject rate 16.6%: about **631 bad** and **3,165 good**.
- Pairs: 631 × 3,165 ≈ **2.0 million** comparisons.
- AUC **0.9224** → about **1.84 million** pairs in the right order.

**The skew, in pairs.** AUC fell from 0.9224 to 0.8984 when the model got the
honest feature: a drop of 0.024, which is about **48,000 more pairs in the wrong
order**.

## Three consequences we saw in the labs

### 1. AUC does not care about the threshold
In Part B the served AUC was **0.8984 at both thresholds**, yet the cost was
₹511 at one and ₹5,783 at the other. AUC measures the **ranking**; cost
measures **one cut through that ranking**.

### 2. AUC is more stable than cost
Lab 12, red build 4: `learning_rate: 0.5`.
- **Cost looked better**: ₹494 a claim, under the ₹500 limit, and 0 bad claims paid.
  Cost at the threshold depends on a handful of bad claims near the cut, so it is
  **noisy**.
- **AUC fell to 0.8924**, below the 0.905 floor. AUC uses all ~2 million pairs, so
  it is **stable**.

A cost-only gate would have shipped a worse model. That is why the release
gate has an **AUC floor**, not just a cost ceiling.

### 3. AUC ignores the scale of the scores
Halve every score and the order does not change, so **AUC stays exactly the same**.
The decisions at a fixed threshold, though, change a lot. So the skew did **two
separate things**:

| Effect | Visible in AUC? |
|---|---|
| **Ranking damage**: risky and safe claims more mixed up (0.9224 → 0.8984) | ✅ yes |
| **Scores shifted down**: more claims slip under the threshold | ❌ no, only in the cost table |

That is why Part B reports AUC **and** the business numbers.

## What AUC does not tell you

| Question | AUC answers it? | Where we check it |
|---|---|---|
| Does the model sort claims by risk? | ✅ | AUC |
| Are the scores honest probabilities (calibrated)? | ❌ | Lab 13, calibration by slice |
| What will a given threshold cost? | ❌ | operating-point table, ₹/claim |
| Is it fair across groups? | ❌ | Lab 13, subgroups (English vs Hinglish) |
| Is it good *near our threshold*? | ❌ | AUC averages over all thresholds; a model can be strong overall and weak exactly where we cut |

## In one line
> **AUC asks how well the model sorts claims by risk. Cost asks what happens where
> you cut the sorted list.** You need both.
