# Lab 8 notes

## A1 · Inventory of the handover (`supplied_model/`)

A deployed model is four things. What did the handover pin?

| Part | Pinned exactly | Pinned loosely | Not pinned at all |
|---|---|---|---|
| **Code** (`train_model.py`) | The 20 feature names, the 7 categorical columns, the train/test split by month (≤ 11 / 12–13), `max_iter=250`, `learning_rate=0.08` | "Exported from `notebooks/claims_v3_FINAL.ipynb`", but the notebook isn't included, so we can't tell whether the export matches what was actually run. Early stopping, `validation_fraction` and `categorical_features="from_dtype"` are left as library defaults, whose meaning can change between sklearn versions | **No `random_state`**: early stopping draws a random 10% validation split each run (pickle: `random_state=None`, `early_stopping='auto'`). No row order fixed (no sort before fit). No git commit or version of the script |
| **Data** (`../data/claims/claims.parquet`) | — | A **relative path**, so it only works when run from inside `supplied_model/`. The DATA_CARD describes the columns and says "extracted 31 Dec 2025" | **No hash, size, row count or date** in the code or card: nothing proves which version of the file trained `model.pkl`. Nothing says which rows were in it when the model was trained |
| **Weights** (`model.pkl`) | The fitted model itself: 91 trees (`n_iter_ = 91`), 20 input features | The pickle records the sklearn version that wrote it (`_sklearn_version = 1.9.1`), but nothing in the handover mentions it | **No record of what produced it**: no data hash, code commit, seed or environment. `rebuild.py`: no rebuild matches it (247–254 decisions differ from the shipped pickle) |
| **Environment** (`requirements.txt`) | — | Four package **names**: `pandas`, `scikit-learn`, `joblib`, `pyarrow` | **No versions** (you get whatever is newest on install day), **no Python version**, no lockfile, no OS, no container. Loading the pickle under a different sklearn may warn or break |

**Summary:** of the four parts, only the code is versioned at all, and by
accident (there's a file, but no seed and no commit). Data, weights and
environment are effectively unversioned. This matches T5 §1: "in most
notebooks, three of the four are unversioned".

---

## Part B · Reproducible training

### B1 · What changed in `params.yaml`

| Change | Why |
|---|---|
| `run_name: honest-seeded` | So MLflow can tell this run from `supplied-transcribed` |
| `model.random_state: 0` | Fixes which 10% early stopping holds out → same `n_iter` every run |
| `early_stopping: auto`, `validation_fraction: 0.1` written out | They were sklearn defaults; now they're pinned in params, not by the library |
| `data.sort_key: claim_id` | Row order must not depend on the file (B4) |
| `assessor_note_length` **removed**, with a comment | The leak (A3): written by the assessor while deciding, so it doesn't exist at prediction time |
| `features.categories` listed explicitly | Documents the values the model expects (B5) |

### B2 · `train.py`

- `load_data()`: reads the path from params, **sorts by `claim_id`**, splits by
  `month_index` using the params ranges.
- `prep()`: columns numeric → categorical → boolean from params; categoricals
  with explicit levels; booleans → int.
- `build_model()`: `HistGradientBoostingClassifier(categorical_features="from_dtype", random_state=…, **hyperparameters)`. No literals except
  `from_dtype`, which the guide specifies.

### Reproducibility table (container, x86_64, Python 3.12.15, sklearn 1.9.1)

| Condition | Level | Evidence |
|---|---|---|
| Two runs, same laptop | **BIT-IDENTICAL** | `repro_checks.txt` (1st block), fingerprint `5e8ad775…` |
| `OMP_NUM_THREADS=1` vs default | **BIT-IDENTICAL** | `repro_checks.txt` (2nd block) |
| Rows shuffled (`random_state=7`), with seed **and** sort | **BIT-IDENTICAL** | `repro_checks.txt` (3rd block), at 0.5 and 0.018 |
| Rows shuffled, **seed only** (sort removed) | **DIFFERENT** | see B4 below |
| Inferred vs explicit categories | **BIT-IDENTICAL** | see B5 below; **negative result** |

### B3 · Threads

No effect: 1 thread and the default give the same fingerprint. Another
suspected cause that **measured zero** on this model.

### B4 · Row order: seed alone is not enough

Temporarily removed the sort (kept `random_state: 0`), trained on the original
and the shuffled file:

| | original order | shuffled |
|---|---|---|
| `n_iter` | 63 | 69 |
| holdout AUC | 0.9224 | 0.9154 |

`check_reproducible.py` refused: `CANNOT COMPARE: the two runs scored
different claims, or in a different order`. That's correct: without the sort
the prediction files themselves are in different orders. So I aligned them by
`claim_id` in a one-off comparison (checker untouched):

| | Result |
|---|---|
| Probabilities that differ | **45,365 of 45,365**, max \|dp\| 0.432 |
| Decisions that differ at 0.5 | **304** (0.67%, ~13 customers a day) |
| Decisions that differ at 0.018 | **5,559** (12.25%, ~245 customers a day) |

Reference: 338 at 0.5, 6,554 at 0.018. Same finding, different exact numbers.
**Why:** the seed fixes *which positions* go to the validation split. Shuffle the
file and those positions hold different claims → a different split → a
different model. Sorting by a stable key closes the gap. The damage is far
bigger at 0.018 than at 0.5, because the cost-optimal threshold sits where many
claims have similar, small probabilities.

*(0.018 is the reference's threshold; rerun with mine after Part D.)*

### B5 · Category order: the trap that didn't fire (negative result)

Temporarily switched `prep()` to the supplied script's `X[c].astype("category")`
and trained into `/tmp/cat_inferred`: **BIT-IDENTICAL** to `/tmp/run1`
(same fingerprint `5e8ad775…`). With sklearn 1.9.1 and
`categorical_features="from_dtype"`, categories are encoded by value, so
inferred vs explicit makes no difference here.

**Kept explicit categories anyway**, and say so honestly: not because it was
broken (it wasn't), but because it documents the values the model expects and
doesn't depend on library behaviour that has changed before. Lab 9 will send
single-claim requests.

### B6 · The honest model beside the others (holdout, months 12–13, 3,796 claims)

| Model | Holdout AUC | Accuracy at 0.5 |
|---|---|---|
| Supplied model (leak in) | 0.9973 | 0.9810 |
| **Honest model (leak out, seeded, sorted)** | **0.9224** | **0.9186** |
| Approve everything | — | 0.8338 |

The AUC fell from 0.997 to 0.922 once the leak was removed: that's the honest
number. Reference 0.9218; mine differs in the 4th decimal (different
`random_state`), which the README says is fine. `n_iter = 63`.

---

## Part C · Versioning

### C3 · MLflow: a missing seed is an error

`params.supplied.yaml` has no `random_state`, and `build_model()` fails on it
with `KeyError: 'random_state'`. **I kept that as an error, not a default.** An
unseeded model is exactly the thing Part B exists to prevent, so the code
refuses to train one silently. To log the "as handed over" run I copied the
frozen file to `/tmp/params.supplied.seeded.yaml` and added only
`random_state: 0`. The frozen copy is untouched (`git diff` empty).

The sort by `claim_id` and the category levels are **not** decisions: the sort
is always applied (a fix, not a setting) and missing category levels are
inferred (B5: bit-identical). So the supplied config runs with everything else
as handed over: leak in, 20 features.

| Run | Leak dropped | Features | Seed | Holdout AUC | Accuracy at 0.5 | n_iter |
|---|---|---|---|---|---|---|
| `supplied-transcribed` | False | 20 | 0 (added in /tmp copy) | 0.9974 | 0.9813 | 84 |
| `honest-seeded` | True | 19 | 0 | 0.9224 | 0.9186 | 63 |

Screenshot of the MLflow comparison: `mlflow.png`.

---

## Part D · The operating point

### D1 · Policy table (holdout, 3,796 claims; raw output in `operating_point.txt`)

| Policy | Threshold | ₹/claim | Automated | Bad claims paid | Reviews |
|---|---|---|---|---|---|
| Review everything (no model) | — | **500** | 0% | 0 | 3,796 |
| Approve everything | — | 17,329 | 100% | 631 | 0 |
| Default | 0.5 | 6,367 | 88.0% | 242 | 456 |
| F1-optimal | 0.194 | 3,722 | 83.4% | 149 | 630 |
| **Cost-optimal** | **0.014** | **494** | **2.4%** | **1** | 3,705 |

Sanity checks: `cost_at(0)` = ₹1,898,000 = 500 × 3,796 exactly; at a threshold
above 1 it equals "approve everything".

Reference: 0.018, ₹466, 14.0%, 4 bad paid. **Mine is close in AUC (0.9224 vs
0.9218) but lands somewhere quite different on cost.** The only configuration
difference is `random_state`, which changes which claims end up with the very
lowest scores. The cost curve near the optimum shows why that matters:

| Threshold | ₹/claim | Automated | Bad paid |
|---|---|---|---|
| 0.012 | 498 | 0.3% | 0 |
| **0.014** | **494** | **2.4%** | **1** |
| 0.015 | 510 | 4.0% | 3 |
| 0.016 | 500 | 6.0% | 3 |
| 0.018 | 510 | 11.8% | 5 |
| 0.020 | 534 | 18.3% | 9 |
| 0.030 | 812 | 46.2% | 38 |

The lowest-scored bad claims sit at p = 0.0129 (₹22,700), 0.0141 (₹47,600),
0.0143 (₹44,200), 0.0161, 0.0169, 0.0183. The entire holdout margin over
"review everything" is ₹6 × 3,796 ≈ ₹23,000, so **any one** of these claims
slipping under the threshold costs more than the model saves. At the
reference's 0.018, my model is **worse than having no model** (₹510).

### D2 · Annual figures (2,000 claims/day)

- The cost-optimal threshold saves **₹0.44 crore a year** against reviewing every claim.
- Choosing the F1-optimal threshold instead would cost **₹236 crore a year** more.
- The default 0.5 threshold costs **12.7×** as much as having no model at all.

### D3 · How sure am I?

**Not very.** At the cost-optimal threshold exactly **one** bad claim is paid
on the holdout, and the whole margin over "review everything" is ₹6 a claim
(1.2%). Move the threshold by 0.001 and the model costs *more* than no model;
retrain with a different seed and the optimum moves (the reference found 14%
automation, I find 2.4%). The ₹494 figure rests on a handful of claims and
should be read as "about break-even", not as a saving. Stretch 3 (bootstrap)
would turn this into an interval; I'd expect it to straddle ₹500 comfortably.

### D4 · To the head of claims operations

*Draft: rewrite in your own words.*

> The new model can safely auto-approve only about 2 in every 100 claims, and
> on our test data that saved roughly ₹6 a claim, which is too small and too
> uncertain to rely on. We recommend keeping every claim with an assessor for
> now, and not using the model's default setting, which would cost about 13
> times more than doing nothing.
