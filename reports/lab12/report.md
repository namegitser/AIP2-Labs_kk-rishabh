# Lab 12: Ship It Continuously — Pipeline, Gate, Canary & Rollback Report

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  
**Team Members:** Krishnkant (`namegitser`), Rishabh Gupta (`rishu765`)  

---

## 1. The Pipeline: Architecture & Ordering

Our CI/CD pipeline (`.github/workflows/ci.yml`) executes on a self-hosted GitHub Actions runner (`aip2`) running inside the isolated development container `aip2-dev-1`.

```mermaid
flowchart LR
    lint["1. lint (14s)"] --> repro["2. reproduce (28s)"]
    repro --> test["3. test (24s)"]
    test --> eval["4. eval-gate (14s)"]
    eval --> img["5. image (16s)"]
    img --> dep["6. deploy (56s)"]
```

### Why Each Job Runs Where It Does:
1. **`lint` (14s):** Runs first. Pure static check with zero heavy dependencies or data fetching. Catches trivial formatting errors, missing/unused imports, and syntax mistakes in under 20 seconds before spending compute on data or training.
2. **`reproduce` (28s):** Runs second. Rebuilds the model artifact from raw data via `dvc repro` and verifies model reproducibility against the committed fingerprint using `same_model.py`. If code, hyperparams, or features changed without committing updated pipeline definitions, CI aborts immediately.
3. **`test` (24s):** Runs third. Pulls the rebuilt bundle from DVC cache and runs unit contract tests (`test_contract_v2.py`) and data leakage/skew guards (`test_no_skew.py`). Ensures inputs/outputs adhere to API contracts and prevents temporal feature leakage.
4. **`eval-gate` (14s):** Runs fourth. Evaluates statistical quality, unit economics, and customer fairness against production bounds (`gate.yaml`). Catches models that compile and pass unit tests but degrade business metrics.
5. **`image` (16s, `main` branch only):** Builds the lean Docker image (`labs/lab11/Dockerfile`) and pushes it to the local private registry (`localhost:18050/claims-triage:<commit_sha>`). Only executed on `main` when all quality checks have passed.
6. **`deploy` (56s, `main` branch only):** Pulls the verified image, boots a candidate container beside a fresh baseline container, splits traffic (80% Stable, 10% Baseline, 10% Canary), runs `canary_check.py` to evaluate runtime health, and either promotes to 100% or triggers automated rollback.

---

## 2. The Evaluation Gate (`gate.yaml`)

Our evaluation gate enforces four bounds derived directly from validation holdout data (Lab 8 & Lab 11):

| Bound | Threshold | Measurement Source | Question Answered |
|---|---|---|---|
| `holdout_auc_min` | `0.905` | Lab 11 retrained model holdout AUC = 0.9138 (95% CI: [0.908, 0.920]) | *Still good?* Catches underfitting/degraded discriminative power |
| `cost_per_claim_max` | `₹500` | Optimal operating point cost = ₹458.10/claim (threshold = 0.017) | *Still worth it?* Guards against excessive triage/review expense |
| `bad_claims_max` | `10` | Holdout set had 6 missed fraudulent claims at operating point | *Still safe?* Prevents leakage of high-risk claims into auto-approval |
| `holdout_auc_max` | `0.950` | Lab 11 ceiling; authentic data max AUC ~0.92 | *Suspiciously good?* Catches label leaks or synthetic target contamination |

### A Regression Only the Gate Sees (Red Build 4):
In Red Build 4, we set `learning_rate: 0.5` in `labs/lab08/params.yaml`.
- All unit tests passed (the model still output valid probabilities and conformed to API contracts).
- Cost dropped to ₹492/claim (which is cheaper than the ₹500 cost ceiling!).
- **However, holdout AUC degraded to 0.8924**, which violated our `0.905` quality floor. A cost-only gate would have shipped this degraded model; our AUC floor caught it in **2m 12s**.

### One Regression the Gate Would Still Pass:
A model that alters demographic fairness or suffers severe latency degradation under concurrency. For example, if a model's inference loop takes 500 ms per claim, `eval-gate` evaluates it offline on static Parquet batches and reports Green because it measures accuracy and cost, not serving latency.

---

## 3. The Canary & The Judge

### Noise Measurement (3.1):
Running 5 trial runs with the identical image across all pools revealed that Stable's $p_{95}$ latency is **$\sim 4.5\times$ higher** than Baseline and Canary:
- **Stable (80% load, ~320 reqs):** $p_{95}$ median = **777.6 ms**
- **Baseline (10% load, ~40 reqs):** $p_{95}$ median = **164.7 ms**
- **Canary (10% load, ~40 reqs):** $p_{95}$ median = **180.6 ms**
- **Canary / Baseline ratio:** **0.87 – 1.70** (median 1.10)

```
Stable (80% load)   ======================================== 777.6 ms
Baseline (10% load) ========= 164.7 ms
Canary (10% load)   ========== 180.6 ms
```

> **Why Canary must compare to Baseline, NOT Stable:**  
> Stable handles $8\times$ more traffic than Canary, causing queuing delays at the Uvicorn/FastAPI worker. If Canary were compared against Stable, an image with a $2\times$ to $3\times$ latency regression would still look "faster" than Stable and get promoted. Baseline receives the exact same 10% load as Canary, isolating genuine performance regressions from load-induced queuing.

### The Judge's Four Rules (`labs/lab12/canary_check.py`):
1. **Sample sufficiency:** `canary["n"] >= 20`. Under 20 requests, statistical variance is too high.
2. **Errors:** `canary["errors"] == 0` and error rate not exceeding baseline. Any 500 crash triggers immediate rollback.
3. **Latency:** `canary["p95_ms"] <= max(baseline["p95_ms"] * 2.2, baseline["p95_ms"] + 15.0)`. Accommodates the natural 0.87–1.70 noise band while catching genuine regressions.
4. **Prediction Fidelity:** `canary["versions"] == [local_version]` and `max_abs_diff <= 1e-3`. Validates that the container serves the exact bundle evaluated by CI and matches offline rescoring.

### What the Canary Caught That CI Could Not (Step 3.3):
In Step 3.3, we injected a serving latency regression into `labs/lab11/app.py`:
- `lint`, `reproduce`, `test`, `eval-gate`, and `image` all passed **Green**.
- In `deploy`, the canary check sent 400 requests:
  - Baseline $p_{95}$: **105.6 ms** (allowed max: $232.3\text{ ms}$)
  - Canary $p_{95}$: **701.2 ms** ($6.6\times$ slower)
- The Judge triggered **`ROLL BACK`**; the router restored 100% traffic to stable in **1.7 s**. Production users were protected from the regression.

---

## 4. Rollback vs. Revert

We timed both recovery mechanisms under identical conditions:

| Recovery Mechanism | Execution Context | Steps Involved | Measured Time |
|---|---|---|---|
| **Local Rollback (`deploy.py rollback`)** | Production Host CLI | `docker start` stopped previous container $\rightarrow$ wait healthy $\rightarrow$ Nginx reload $\rightarrow$ stop current | **8.1 seconds** |
| **Full CI/CD Revert (`git revert` push)** | GitHub Actions Pipeline | Commit push $\rightarrow$ lint $\rightarrow$ reproduce $\rightarrow$ test $\rightarrow$ eval-gate $\rightarrow$ Docker build $\rightarrow$ canary $\rightarrow$ promote | **192 seconds** (3m 12s) |

### What to do first under pressure:
**Execute the local emergency rollback (`deploy.py rollback`) first.**  
In an active production outage, 8 seconds restores full availability to users immediately. Waiting 3 minutes and 12 seconds for CI/CD leaves users broken for 24 times longer. Once production is stable, author and push `git revert` to permanently sync Git repository history.

---

## 5. Surprise & Negative Result

### One Surprise:
During the Step 4.3 stress test, we hammered the service with 8 concurrent clients (1,267 requests at 21.1 req/s) and triggered **two full rollbacks back-to-back**. Remarkably, **0 requests were dropped** (0 errors). This occurred because `deploy.py` only rewrites the Nginx configuration after Docker confirms the replacement container is healthy (`/ready` = 200), and Nginx handles configuration reloads via `SIGQUIT`, gracefully draining active worker connections without terminating open TCP sockets.

### One Negative Result:
Comparing the Canary to Stable directly is completely invalid. Stable's $p_{95}$ latency under 80% traffic was $777.6\text{ ms}$, while Canary under 10% traffic was $180.6\text{ ms}$. If we had implemented a naive canary rule comparing Canary directly to Stable, our broken $701\text{ ms}$ candidate from Step 3.3 would have appeared *faster* than Stable and been promoted to production. Only the fresh, equally-loaded Baseline container revealed the real regression.
