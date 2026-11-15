# Lab 11 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container**, in `/workspace`, unless it
says *on your laptop*. Roles as before: driver, navigator, skeptic, rotated
every part. **Coding agents are allowed**: the skeptic also keeps
`reports/lab11/agent_log.md` (what the agent wrote, what you changed, what it
got wrong).

---

## The lab in one line

> The feature has one name and two meanings. Find both, price the difference,
> make it one, and make it impossible to split again unnoticed.

---

## Before you sit down

- [ ] `START_HERE_LAB11.md` done: Lab 11 zip unpacked, `git pull`, Lab 8 and
      Lab 9 pipeline green (`dvc repro` runs nothing, or finishes)
- [ ] `artifacts/lab08/operating_point.json` exists (your Lab 8 Part D)
- [ ] OVERVIEW read; T5 §4 reread

> ⚠️ **The one that will bite you.** Run the Part B damage report **before**
> Part C retrains the model. After Part C, `artifacts/lab08/` holds the new
> model, and "as evaluated" no longer means what it did.

---

# 0 · Setup — 10 min

```bash
mkdir -p reports/lab11
dvc status              # expect: everything up to date
```

Start `reports/lab11/agent_log.md`: agent, model, and a line per task.

---

# 1 · Part A — discover — 35 min

**Why.** Most skew is found by reading the job that produced a column.

**1.1 — `A1`.** Read `labs/lab11/batch_job.sql`, especially the `OVER (...)`
clause, and the `claims_in_last_90d` row of `data/claims/DATA_CARD.md`. Two
sentences in your notes: what it counts, and what the name promises.

**1.2 — `A2`.** In `labs/lab11/features.py`: first the definition **in words**
in the docstring box, agreed by all three (CODE_GUIDE §2 lists the questions it
must answer). Then `claims_in_last_90d()`.

**1.3 — `A3`.**

```bash
python labs/lab11/skew_report.py --compare | tee reports/lab11/compare.txt
```

> **Checkpoint.** With the reference definition: differ on **100.0%**, on
> **22.4%** beyond the self-count, means **1.533 vs 0.266**, and 0 rows where
> online > batch. If your online mean is close to 1.5, your definition counts
> the claim itself.

Answer the report's question in your notes: why can online never exceed batch?

---

# 2 · Part B — the damage — 25 min

**Why.** Offline evaluation used the batch column on both sides. This is the
first time anyone scores the model on what the service can actually know.

**2.1 — `B1`.** At your Lab 8 cost-optimal threshold (read from
`operating_point.json`):

```bash
python labs/lab11/skew_report.py --damage | tee reports/lab11/damage_cost_opt.txt
```

**2.2 — `B2`.** At your Lab 8 **F1-optimal** threshold (from your Lab 8
`operating_point.txt`; the reference's is 0.225):

```bash
python labs/lab11/skew_report.py --damage --threshold 0.225 | tee reports/lab11/damage_second_threshold.txt
```

> Reference: AUC 0.9218 → **0.9025** either way. At 0.018: ₹466 → ₹482. At 0.225:
> reject recall 0.750 → **0.631**, ₹3,771 → **₹6,059** per claim.

**2.3 — `B3`.** Three sentences: why the same skew costs ₹16 a claim at one
threshold and ₹2,288 at the other.

---

# 3 · Part C — one definition — 45 min

**Why.** The model must be trained on the same meaning it will be served.

**3.1 — `C1`.** Add this stage **above** `train` in `dvc.yaml`:

```yaml
  features:
    cmd: python labs/lab11/build_features.py
    deps:
      - data/claims/claims.parquet
      - labs/lab11/features.py
      - labs/lab11/build_features.py
    outs:
      - artifacts/features/claims_features.parquet
      - artifacts/features/history.parquet
```

Then, in the `train` stage's `deps`, replace `data/claims/claims.parquet` with
`artifacts/features/claims_features.parquet` and add `labs/lab11/features.py`.
In `labs/lab08/params.yaml`, set `data.path` to
`artifacts/features/claims_features.parquet` and change `run_name`.

```bash
dvc repro           # features -> train -> operating_point -> bundle, ~5 s
dvc dag             # draw it in your notes
```

**3.2 — `C2`.**

```bash
grep -E "auc|n_iter|finger" artifacts/lab08/metrics.json
python labs/lab08/operating_point.py | tee reports/lab11/operating_point_v2.txt
```

> Reference: AUC **0.9162**; cost-optimal 0.017 → **₹498/claim, 6.6%** automated;
> the bundle's `model_version` changes to the new fingerprint.

**3.3 — `C3`.**

```bash
python labs/lab11/bootstrap.py | tee reports/lab11/bootstrap.txt
```

> Reference: ₹465–550, beats review-everything in **59.5%** of resamples.

**3.4 — `C4`.** Two sentences restating Lab 8's business case. Then commit:
`git add -A && git commit -m "Lab 11: one definition, retrained" && dvc push`.

---

# 4 · Part D — the v2 service and the guards — 50 min

**Why.** The service must compute the feature with the same code, from data it
is given at run time, and a test must fail if that ever stops being true.

**4.1 — `D1`. The service.**

```bash
cp labs/lab09/app.py labs/lab11/app.py      # then make the changes in CODE_GUIDE §5
MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
    pytest -q labs/lab11/test_contract_v2.py | tee reports/lab11/contract_v2_inprocess.txt
```

> **Checkpoint.** 18 passed.

**4.2 — `D2`. The image.** Write `labs/lab11/Dockerfile` and
`labs/lab11/Dockerfile.dockerignore` from your Lab 9 ones (CODE_GUIDE §6).

```bash
docker build -f labs/lab11/Dockerfile -t claims:lab11 .
```

**4.3** Give the history to Docker as a **volume**, not a file in the image,
exactly as in Lab 10 (CONCEPTS, "Data is not code"):

```bash
docker volume create claims-history
docker create --name loader -v claims-history:/data claims:lab11
docker cp artifacts/features/history.parquet loader:/data/history.parquet
docker rm loader
```

**4.4** Run it, and wait **with a deadline**:

```bash
docker rm -f claims 2>/dev/null
docker run -d --name claims -p 18001:8000 -v claims-history:/data:ro claims:lab11
timeout 30 bash -c 'until curl -sf http://host.docker.internal:18001/ready; do sleep 0.5; done'; echo
docker logs claims | tail -5
```

> ⚠️ **If it crashes at start,** read `docker logs claims` before you change
> anything, and work out why the in-process tests in 4.1 could not have seen
> it. If you did not move `pyarrow` into the serving dependencies in Lab 10,
> that is the cause: CONCEPTS, "Serving dependencies". After `uv lock`, rebuild
> the image and repeat 4.4.

**4.5 — `D3`.**

```bash
BASE_URL=http://host.docker.internal:18001 pytest -q labs/lab11/test_contract_v2.py | tee reports/lab11/contract_v2_container.txt
docker run --rm --entrypoint sh claims:lab11 -c "ls /data 2>&1"     # the image itself holds no history
```

**4.6 — `D4`. The guards.** Write the four tests (CODE_GUIDE §4).

```bash
MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
    pytest -q labs/lab11/test_no_skew.py | tee reports/lab11/guards.txt
```

**4.7 — `D5`. Break it twice.** Keep everything in `reports/lab11/red_demos.txt`.

*Red 1: training goes back to the batch column.* Set `data.path` in
`labs/lab08/params.yaml` back to `data/claims/claims.parquet`, `dvc repro`, and
rerun the guards. Which one fails?

*Red 2: the window becomes centred.* Change your definition so it counts
other claims within 90 days either side, `dvc repro`, and rerun the guards.
Which one fails? Which one still passes, and why?

Then **put both back**, `dvc repro`, and confirm 4 / 4.

> Reference: each red fails **exactly one** guard: Red 1 the end-to-end test,
> Red 2 the no-future test.

---

# 5 · Show & tell — three teams, 4 minutes each

1. The SQL line and your definition in words (1 min)
2. The damage at two thresholds (1 min)
3. The restated business case (1 min)
4. A red demo, live if you dare (1 min)

**Before you leave:** `docker rm -f claims`.

---

## Deliverables checklist

- [ ] `labs/lab11/`: `features.py`, `app.py`, `test_no_skew.py`, `Dockerfile`, `Dockerfile.dockerignore`
- [ ] `dvc.yaml` with `features`; `dvc.lock`; `labs/lab08/params.yaml`; `pyproject.toml` + `uv.lock`
- [ ] `reports/lab11/`: `compare.txt`, `damage_cost_opt.txt`, `damage_second_threshold.txt`,
      `operating_point_v2.txt`, `bootstrap.txt`, `contract_v2_inprocess.txt`,
      `contract_v2_container.txt`, `guards.txt`, `red_demos.txt`, `agent_log.md`
- [ ] `report.md` (≤ 3 pages), `CONTRIBUTIONS.md`
- [ ] `git tag lab11 && git push --tags` (on your laptop)

---

## If something goes wrong

| Symptom | Cause |
|---|---|
| `NotImplementedError: Part A` | `claims_in_last_90d()` not written yet |
| Online mean ≈ 1.5, not ≈ 0.27 | Your definition counts the claim itself |
| `online > batch` on some rows | Your window reaches further back than 90 days, or counts claims on other policies |
| `KeyError: 'claims_in_last_90d_batch'` | You replaced `add_point_in_time_features()`; it is provided, so restore it |
| Damage report shows almost no difference | You ran it after Part C: the model is already retrained. Your Lab 8 model is reproducible, so rebuild it exactly: `git show lab09:labs/lab08/params.yaml > /tmp/batch.yaml && python labs/lab08/train.py --params /tmp/batch.yaml --out artifacts/lab08_batch --no-mlflow`, then `skew_report.py --damage --model-dir artifacts/lab08_batch --threshold <your Lab 8 threshold>` |
| `Parameters ... are missing` / stage did not rerun | Block-style YAML; `params.yaml` path unchanged? `dvc status` says what it thinks changed |
| Contract v2: valid claims get 422 | `claim_date` must be a `date`, not `str`; `policy_id` pattern `^AUR-\d{7}$` |
| Container exits at start: `Unable to find a usable engine; tried using: 'pyarrow'` | `pyarrow` is not in the serving dependencies (Lab 10 should have moved it). CONCEPTS, "Serving dependencies" |
| `FileNotFoundError: /data/history.parquet` | The volume is not mounted (`-v claims-history:/data:ro`), or the `docker cp` into the loader was skipped |
| `curl` loop never ends | No deadline. Use `timeout 30 bash -c '...'`, then read `docker logs claims` |
| End-to-end guard fails only on some claims | You compare to more decimals than the service returns: round to 6 |
| `uv lock` fails in the container | Run it from `/workspace`; it rewrites only `uv.lock`, and the environment in `/opt/venv` does not change |

**Stuck for more than ten minutes? Ask.**

---

## The sentence to leave with

> ### One feature, one definition, one place in the code, and a test that proves it.
