# Lab 11 — the code: what is written for you, and what is yours

**Coding agents are allowed.** Log which files or functions an agent wrote in
`reports/lab11/agent_log.md`. You must be able to defend any line you submit.

| File | Status | Part |
|---|---|---|
| `batch_job.sql` | **provided**: the nightly job that produced the training column. Read it | A |
| `features.py` | provided + **yours**: the definition in words, and `claims_in_last_90d()` | A |
| `skew_report.py` | **provided** | A, B |
| `build_features.py` | **provided**: runs your definition over every claim | C |
| `bootstrap.py` | **provided**: 95% interval on ₹/claim at a fixed threshold | C |
| `dvc.yaml` (repo root) | **yours to extend**: a `features` stage; `train` depends on it | C |
| `labs/lab08/params.yaml` | **yours to edit**: `data.path` → the feature table | C |
| `app.py` | **yours**: start from `cp labs/lab09/app.py labs/lab11/app.py` | D |
| `test_contract_v2.py` | **provided, do not edit to pass** | D |
| `test_no_skew.py` | fixtures provided + **four tests yours** | D |
| `Dockerfile`, `Dockerfile.dockerignore` | **yours**: start from Lab 9's | D |
| `load.py` | **provided**: Lab 9's load generator, sending v2 requests | stretch |
| `pyproject.toml`, `uv.lock` (repo root) | **yours to change**, once, in Part D | D |

---

## 1 · `batch_job.sql` (provided)

The job that built `data/claims/claims.parquet`, including
`claims_in_last_90d`. Look at the window frame in the `OVER (...)` clause, and
work out exactly which rows it counts for a given claim. Then read
`data/claims/DATA_CARD.md`'s description of the column and compare.

---

## 2 · `features.py`

### Provided

| Piece | What it does |
|---|---|
| `filing_seq("CLM-1020746")` | → `1020746`. Claim ids are assigned in filing order (DATA_CARD) |
| `History.from_frame(df)` / `.from_parquet(path)` | indexes every claim by policy: `history.by_policy[policy_id] = (seq, day)`, two aligned numpy arrays sorted by filing order; `day` is days since 2000-01-01 |
| `_day(date)` | a date → the same day number |
| `add_point_in_time_features(claims)` | the training-side path: calls **your** `claims_in_last_90d()` on every claim, keeps the batch value as `claims_in_last_90d_batch` |

### Yours

**1. The definition, in words**, in the box in the module docstring. It must
answer:

- Does the claim count itself?
- Which other claims are eligible: filed before it, dated before it, or both?
- Is the window 90 days *up to* the claim's date? Inclusive of day 90? Of the
  same day?
- What does a policy with no history get?

**2. `claims_in_last_90d(history, policy_id, claim_id, claim_date) -> int`**, exactly
that sentence. About six lines of numpy. It is called once per claim at serving
time, so no DataFrame filtering per call: index the policy's arrays.

> **Done when:** `python labs/lab11/skew_report.py --compare` runs and the online
> mean is far below the batch mean. The reference definition gives **0.266**
> against **1.533**. A different defensible definition gives a different
> number. Defend it in the report.

---

## 3 · `skew_report.py` (provided)

```bash
python labs/lab11/skew_report.py --compare                        # Part A
python labs/lab11/skew_report.py --damage                         # Part B, at your cost-optimal threshold
python labs/lab11/skew_report.py --damage --threshold 0.225       # Part B, another threshold
```

Imports **your** `features.py` and **your** Lab 8 `prep()`. `--damage` loads
`artifacts/lab08/model.joblib` (the model trained on the batch column) and
scores the holdout twice:

| | `claims_in_last_90d` is… |
|---|---|
| **as evaluated** | the batch column: what your Lab 8 numbers used |
| **as served** | your point-in-time value: what the service can know |

It reports AUC, automation, reject recall, bad claims paid and ₹/claim for
both, plus the number of decisions that change and the difference in ₹ a year.
Output also goes to `artifacts/lab11/skew_report.json`.

> Run `--damage` **before** you retrain in Part C. Afterwards,
> `artifacts/lab08/` holds the new model and the "as evaluated" column no
> longer means what it did.

---

## 4 · `test_no_skew.py` (fixtures provided, tests yours)

```bash
MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
    pytest -q labs/lab11/test_no_skew.py
```

**Provided fixtures:** `table` (the feature table from `build_features.py`),
`history` (a `History` from `history.parquet`), `app_module` (your
`labs/lab11/app.py`, loaded the way the contract test loads it).

**Yours: four tests, four different ways the skew comes back.**

| Test | Guards against | Must fail when… |
|---|---|---|
| `test_service_uses_the_shared_definition` | someone re-implements the feature inside the service | `app.py` defines its own counting function |
| `test_training_features_equal_online_features` | the training table built some other way | the table's column ≠ your function, on a sample of ≥ 1,000 claims |
| `test_definition_never_sees_the_future` | a centred or forward window creeping into the definition | deleting every claim filed after a claim changes that claim's value |
| `test_service_reproduces_the_pipeline` | end to end: service and pipeline disagree | `/predict` ≠ `artifacts/lab08/predictions.parquet` for real holdout claims (compare `p_reject` to 6 dp, the precision the service returns) |

> **Done when:** 4 passed, **and** you have seen each of at least two of them
> fail for the reason in its row (RUNSHEET §4.6).

---

## 5 · `app.py` (yours, from Lab 9's)

Start from your Lab 9 service: `cp labs/lab09/app.py labs/lab11/app.py`.
Change:

| In Lab 9 | In Lab 11 |
|---|---|
| the client sends `claims_in_last_90d` | the client sends **`policy_id`** (`AUR-` + 7 digits) and **`claim_date`** (a date), and must **not** send `claims_in_last_90d`. `test_contract_v2.py` checks both |
| `claim_id` any short string | `CLM-` + 7 digits: filing order comes from it |
| the model loads at startup | the model **and the claims history** (`HISTORY_PATH`, default `/data/history.parquet`) load at startup |
| `to_frame()` uses the request as sent | `to_frame()` adds `claims_in_last_90d` computed by **`features.claims_in_last_90d`**: imported, never copied |
| `/ready` reports the model | `/ready` reports the model and the history (e.g. the number of policies loaded) |

Import `features` from the same folder: in the image both files sit in `/app`;
in development, `labs/lab11/` is on the path if you add it (the reference does
`sys.path.insert(0, str(Path(__file__).resolve().parent))`).

---

## 6 · `Dockerfile` + `Dockerfile.dockerignore` (yours, from Lab 9's)

Differences from Lab 9:

- copy `labs/lab11/app.py` **and** `labs/lab11/features.py`
- set `HISTORY_PATH=/data/history.parquet`
- **do not** admit `artifacts/features/` in the allowlist: the history is data,
  and arrives on a volume at run time (RUNSHEET §4.4)
- it needs `pyarrow` in the serving dependencies: done in Lab 10 if your
  history service worked in its container; otherwise the image crashes at start

---

## 7 · `test_contract_v2.py`, `load.py` (provided)

The Lab 9 contract with v2 fields: 18 tests. The three new ones are that the
client-side `claims_in_last_90d` is refused, and that a malformed `policy_id`
and an impossible date (`2025-02-30`) are refused. Same two modes as Lab 9:
in-process (`MODEL_DIR` and `HISTORY_PATH` set) or `BASE_URL`.

`load.py` is Lab 9's load generator sending v2 requests, for the stretch.
