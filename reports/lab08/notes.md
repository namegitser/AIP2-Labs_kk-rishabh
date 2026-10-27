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
