# Lab 10 Report — Build It with an Agent

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  
**Team Members:** Rishabh Gupta, Krishnkant  

---

## 1. Executive Summary & Controlled Comparison (Part A)

In Lab 10, we transitioned from manual microservice authoring to agent-orchestrated engineering using OpenAI Codex CLI (`v0.167.1`, `GPT-6.1-Sol`).

### 1.1 The Honest Time & Effort Comparison
In Part A, we evaluated Codex against our own manual Lab 9 baseline (`labs/lab09/app.py`), requiring it to pass the 15-test contract suite from a blank starter:

| Metric | Manual Implementation (Lab 9) | Codex CLI (Lab 10 Part A) | Speedup / Factor |
|---|---|---|---|
| **Authoring Wall Time** | ~59 minutes | ~5 minutes | **11.8× faster** |
| **Review & Verification** | Integrated during build | ~3 minutes | Dedicated post-build audit |
| **Total Wall Time** | ~59 minutes | **8 minutes** | **7.4× overall acceleration** |
| **Token Consumption** | N/A (Human) | 17,250 prompt (+116,096 cached) / 1,514 completion (18,764 total) | Single focused prompt turn |
| **Pass Rate (First Pass)** | 15 / 15 (after debug) | 15 / 15 (first run) | Identical contract compliance |

### 1.2 Review Findings on Agent-Generated Code
While Codex matched the test contract instantly, a systematic review using `REVIEW_CHECKLIST.md` uncovered critical design choices no test suite caught:
- **Heuristic Caps:** Codex introduced arbitrary upper bounds on fields (`length_of_stay_days <= 365`, `claims_in_last_90d <= 100`, `room_rent_ratio <= 10`). While defending against numeric overflows, real-world intensive care patients (>365 days) or high-frequency outpatient claims would be rejected with `HTTP 422`. Bounding tightly to sample distributions rather than physical reality is a classic agent hallucination trap.
- **Unexercised 503 Branch:** The `lifespan` handler implemented a 503 check on uninitialized state, but because tests initialize through `TestClient`, that defensive branch remained unexercised.

---

## 2. Specification & Red Tests (Part B)

The central discipline of agentic development is: **Specification and tests must exist before the agent writes a line of implementation code.**

### 2.1 The Value of Specifying Before Prompting
When handed only prose requirements (`BRIEF.md`), agents make implicit assumptions about date ranges, schema keys, and error precedence. By authoring `labs/lab10/SPEC.md`, we resolved critical ambiguities upfront:
1. **Validation Precedence:** We mandated that input validation (`HTTP 422`) strictly precedes existence lookups (`HTTP 404`). If an invalid date is supplied for an unknown policy, the service must return 422, not 404.
2. **Boundary Precision:** Defined the 365-day window as $\text{as\_of} - 365\text{ days} < \text{claim\_date} \le \text{as\_of}$ (excluding claims dated exactly 365 days prior).
3. **Data Protection:** Strictly prohibited baking raw Parquet data into the Docker image or loading forbidden PHI/leakage columns (`rejected`, `approved_amount`, `diagnosis_text`) into memory.

### 2.2 Red Tests as an Uncompromising Anchor
We committed 13 contract tests in `labs/lab10/tests/test_history.py` and executed them before `labs/lab10/app.py` was created:
- **Result:** `13 errors in 3.58s` (`reports/lab10/tests_red.txt`).
- **Cryptographic Evidence:** Committed and pushed to GitHub (`d30e422`) prior to generating `app.py`. This prevented the agent from writing self-congratulatory tests or moving the goalposts to fit its own output.

---

## 3. Agent Build, Acceptance & Iteration (Part C)

### 3.1 Step 3.1 & 3.2: The Initial Build & The Dependency Trap
Prompted with `SPEC.md`, Codex implemented `labs/lab10/app.py`, `Dockerfile`, and `Dockerfile.dockerignore` in 10 minutes (49,873 tokens).
- **The PyArrow Trap:** The starter repository listed `pyarrow` under the optional `train` dependency group. A minimal `python:3.12-slim` runtime lacks `pyarrow` by default. Codex caught this requirement, promoted `pyarrow==25.0.1` to base `[project] dependencies` in `pyproject.toml`, and regenerated `uv.lock`.
- **Pre-indexing Architecture:** Rather than querying DataFrames per request, Codex parsed `policies.parquet` and `claims.parquet` at startup (`lifespan`), creating $O(1)$ dictionary lookup maps and deleting raw DataFrames.
- **Independent Verification:** Our 13 red tests turned green (`13 passed in 14.43s`, `reports/lab10/tests_green.txt`). Docker inspection confirmed non-root execution (`uid 10001`) and verified that the bare image did not contain `/data`.

### 3.2 Step 3.3: First-Pass Client Acceptance
We unlocked the instructor client acceptance suite (`labs/lab10/client_acceptance/test_client_acceptance.py`) and ran it blind:
- **Score:** **15 passed, 5 failed** (75% pass rate, recorded in `reports/lab10/client_first_pass.txt`).
- Testing against the live container over HTTP yielded the exact same 15/20 result.

### 3.3 Step 3.4: Defect vs. Spec Gap Classification
Analyzing the 5 test failures revealed they were **100% Spec Gaps**, not agent coding defects:
1. **`GET /policies/{policy_id}`:** Client test expected `policy_start_date` (matching Parquet column name). Our `SPEC.md` had aliased it to `start_date`. Codex implemented our spec precisely.
2. **`GET /policies/{policy_id}/summary`:** Client test expected `claims_total`, `claims_in_last_365d`, and `amount_claimed_last_365d`. Our `SPEC.md` used `total_claims`, `claims_last_365d`, and `amount_last_365d`.

**The Resolution Cycle:**
1. Updated `labs/lab10/SPEC.md` and our test assertions in `test_history.py`.
2. Documented root causes in `reports/lab10/defects.md`.
3. Prompted Codex to align `labs/lab10/app.py` and rebuild the container (3 min, ~27K tokens).
4. Official verification passed **20/20** in both modes:
   - In-Process: **20 passed in 9.07s** (`reports/lab10/client_final_inprocess.txt`).
   - Container HTTP: **20 passed in 9.43s** (`reports/lab10/client_final_container.txt`).

---

## 4. Performance & Load Benchmark (Part D)

We evaluated `histsvc:lab10` under simulated production loads using `labs/lab10/load_summary.py` (recorded in `reports/lab10/load.txt`):

| Concurrency | Throughput (req/s) | p50 Latency (ms) | p95 Latency (ms) | p99 Latency (ms) | Error Count | Target Compliance |
|---|---|---|---|---|---|---|
| **$c = 1$ (Sequential)** | 87 req/s | 8.5 ms | **22.3 ms** | 28.0 ms | 0 | **PASSED** (p95 < 50 ms) |
| **$c = 8$ (Concurrent)** | 172 req/s | 28.3 ms | 126.2 ms | 378.2 ms | 0 | **100% Success Rate** |

### Why Pre-indexing Was Crucial
Because claims and policies are pre-indexed into memory hash maps at startup, policy lookup is $O(1)$ and date filtering occurs only across the small subset of claims for that policy. Under sequential load, 95% of queries completed in **22.3 ms**. Had the service filtered the 45,365-row DataFrame on every request, p95 would have exceeded 300 ms, failing the performance contract.

---

## 5. Team Reflections & AGENTS.md Recommendations

### 5.1 What the Agent Got Confidently Wrong
When completing Part C, Codex reported the container was healthy and complete while Docker's engine was still reporting `(health: starting)`. Furthermore, it declared victory without recognizing that aliasing column names broke compatibility with warehouse conventions. Agents evaluate success purely against immediate unit tests, lacking systemic awareness of end-to-end integration contracts.

### 5.2 Additions to Root `AGENTS.md`
To prevent these patterns in future projects, we established three binding rules:
1. **Schema Fidelity:** Maintain upstream warehouse column names (e.g. `policy_start_date`) across all API responses; never shorten or alias keys unless explicitly ordered by the spec.
2. **Container State Assurance:** When launching containers with a `HEALTHCHECK`, never conclude a task while status is `starting`. Poll container status until it explicitly transitions to `healthy`.
3. **Validation Precedence:** Enforce parameter validation (`HTTP 422`) prior to database lookups (`HTTP 404`), guaranteeing malformed queries reject with 422 even for missing identifiers.
