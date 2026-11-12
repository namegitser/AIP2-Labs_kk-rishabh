# Lab 9 Report — Serve It, Contain It
**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  
**Team Members:** Rishabh Gupta, Krishnkant  

---

## 1. The Contract (`app.py`)

### 1.1 Type Decisions & Domain Enforcements
The request schema (`Claim`) is the strict contract between callers and the serving infrastructure. We derived all categorical types directly from historical data (`data/claims/claims.parquet`) rather than from memory or documentation:
- **Categoricals (`Literal[...]`):** `Plan` (`bronze`, `gold`, `platinum`, `silver`), `Language` (`en`, `hi-en`), `Channel` (`agent`, `app`, `branch`, `email`), `DiagnosisGroup` (18 clinical categories), `AdmissionType`, `HospitalNetwork`, and `ClaimRoute`. Passing an unseen category (e.g., `plan="diamond"`) does not crash scikit-learn; instead, tree ensembles route unseen categories arbitrarily down default splits, returning high-confidence bogus probabilities. Enforcing `Literal` stops this at the boundary.
- **Numeric Bounds (`Field(...)`):** Enforced domain reality: `claim_amount: float = Field(gt=0)`, `claim_to_si_ratio: float = Field(ge=0.0, le=1.0)` (rejecting ratios >1.0 as upstream data corruptions), and `eldest_age: int = Field(ge=0, le=120)`.
- **Batch Boundary:** `Batch.claims = Field(min_length=1, max_length=500)` prevents single client requests from monopolizing CPU threads.

### 1.2 Boundary Defense: `extra="forbid"` and the Target Leak
By default, Pydantic silently ignores extra payload fields. We explicitly set `model_config = ConfigDict(extra="forbid")`. 
In Lab 8, `assessor_note_length` caused severe target leakage (+0.44 AUC) because it is written by a human assessor *after* audit. A client sending `assessor_note_length` demonstrates an architectural misunderstanding of *when* this service runs. Silently dropping it conceals caller-side integration bugs. With `extra="forbid"`, the service returns `HTTP 422 Unprocessable Entity` explicitly naming the field on day one.

### 1.3 422 vs 500: Mitigating Retry Storms
In microservice architectures, HTTP 500 signals internal server malfunction, triggering automated exponential backoff retries. Malformed input must **never** return 500; returning 422 clearly informs callers that the payload is invalid and non-retryable. In-process and containerized suites verified 10 distinct malformed cases, non-JSON bodies, and oversized batches all return 422 with actionable error details (`reports/lab09/contract_inprocess.txt`).

---

## 2. Container Engineering: Naive vs. Production

### 2.1 Side-by-Side Image Comparison

| Decision | Naive Image (`claims:naive`) | Production Image (`claims:lab09`) | Delta / Architectural Driver |
|---|---|---|---|
| **Base Image** | `python:3.12` | `python:3.12-slim` | **-1,036 MB** (drops Debian build toolchain, GCC, and dev headers) |
| **Build Architecture** | Single-stage | Multi-stage (builder $\rightarrow$ runtime) | Leaves `uv` binary, build caches, and temporary files behind |
| **Dependencies** | Unpinned `pip install` (707 MB) | `uv sync --frozen --no-dev` (371 MB) | **-336 MB** in `.venv` (excludes DVC, MLflow, pytest, ruff) |
| **Build Context** | 23.56 MB transferred (6.2s) | **320 Bytes** transferred (0.5s) | **73,000× reduction** via allowlist `Dockerfile.dockerignore` |
| **Total Disk Size** | **2.66 GB** | **656 MB** | **-2.00 GB (-75.3% reduction)** |
| **Runtime User** | UID `0` (`root`) | UID `10001` (`app`) | Least-privilege container security |
| **Data Security** | Leaked `claims.parquet`, `.git`, `mlflow.db` | **Zero leaks** (only `app.py` & `bundle/` copied) | Prevents confidential patient & intellectual property leakage |
| **Readiness Probe** | None | Python `urllib` checking `/ready` | Orchestrator routes traffic only when model is deserialized |

### 2.2 Cold Start Dynamics
Measured via `cold_start.py` across 3 independent container launches (`reports/lab09/cold_start.txt`):
- Container spawn to first HTTP 200 on `/ready`: **9.08 s – 11.76 s** (average ~10.5 s).
- Model deserialization (`load_bundle`): **3,420 ms – 3,968 ms**.
- Docker container health marked `(healthy)`: **12.9 s – 14.4 s**.
- **Operational Implication:** In autoscaling or rolling deployments, container startup incurs a ~10-second latency tax. Because Docker's `HEALTHCHECK` probes `/ready` (which raises 503 until `joblib.load` finishes), orchestrators do not route live user traffic during this initial warmup window.

---

## 3. Performance, Load & Sizing (Part C)

### 3.1 Closed-Loop Load Benchmark (`reports/lab09/load.txt`)

| Mode | Concurrency ($N$) | Batch Size | Requests | Throughput (`claims/s`) | $p50$ Latency | $p95$ Latency | Mean Latency |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Single `/predict` | 1 | 1 | 227 | **15.1** | 67.9 ms | 113.7 ms | 66.2 ms |
| Single `/predict` | 8 | 1 | 194 | **12.7** | 638.2 ms | 881.8 ms | 628.1 ms |
| Single `/predict` | 32 | 1 | 211 | **13.4** | 2,286.9 ms | 3,321.6 ms | 2,354.0 ms |
| Batch `/predict/batch` | 4 | 10 | 667 | **443.2** | 85.8 ms | 126.6 ms | 90.2 ms |
| Batch `/predict/batch` | 4 | 50 | 579 | **1,923.8** | 99.9 ms | 153.8 ms | 103.9 ms |

*(Across teammates' laptops, single-request saturated throughput spans 15–51 claims/s depending on CPU throttling, but all runs display identical queueing kinetics).*

### 3.2 The Knee and Little's Law
- **The Knee:** Occurs immediately at **$c=1$**. The single Python Uvicorn worker process saturates a single CPU core at low concurrency. Increasing concurrency from 1 to 32 yields zero throughput gain (~13–15 claims/s), while tail latency ($p95$) balloons by **29×** (from 113 ms to 3,321 ms). Adding clients past the knee buys only queue wait time.
- **Little's Law Validation:** Concurrency $N = X \times R$ (Throughput $\times$ Mean Latency):
  - $N=1$: $15.1 \times 0.0662\text{ s} = \mathbf{1.00}$
  - $N=8$: $12.7 \times 0.6281\text{ s} = \mathbf{7.98} \approx 8$
  - $N=32$: $13.4 \times 2.3540\text{ s} = \mathbf{31.54} \approx 32$
  Little's law holds across all single-request runs, mathematically demonstrating that latency past $c=1$ is pure queueing delay.

### 3.3 The Economics of Batching
Batching 50 claims at concurrency 4 delivers **1,923.8 claims/s**—a **127× throughput improvement** over single claims at $c=1$, while keeping $p95$ latency exceptionally low (**153.8 ms**).
- **Why:** Every HTTP request carries fixed overhead: TCP handshake, HTTP header parsing, Pydantic JSON deserialization, and Pandas DataFrame allocation. Scikit-learn's underlying matrix multiplication and tree traversals are C-vectorized and nearly instantaneous. Single requests pay the fixed overhead once per claim; batching amortizes fixed overhead across 50 claims. Furthermore, 4 batch clients maintain only 4 requests in flight, preventing deep operating system socket queues.

### 3.4 Workload Sizing & Managerial Recommendation (C4)
Aurora Insurance files **2,000 claims/day**, equivalent to an average arrival rate of:
$$\lambda = \frac{2,000 \text{ claims}}{86,400 \text{ seconds}} \approx \mathbf{0.023 \text{ claims/second}} \quad (\text{one claim every } 43.5 \text{ seconds})$$
- At 15.1 claims/s single-request capacity, a single container clears a whole day's volume in **132 seconds (2.2 minutes)**.
- At 1,923.8 claims/s batch capacity, it clears a whole day's volume in **1.04 seconds**.
- **Recommendation:** Live claims should be served one-by-one via `/predict` with instant ~68 ms latency. There is zero business justification for allocating engineering time or cloud budget to multi-replica autoscaling clusters, load balancers, or GPUs for a workload consuming 2 minutes of CPU daily. Engineering effort must be concentrated on continuous input data validation, concept drift detection, and threshold monitoring.

---

## 4. Reproducibility & Cross-Machine Rebuild (Part D)

### 4.1 Rebuild Evidence (`reports/lab09/teammate.txt`)
A second container instance (`claims-b`) was spun up on port 18002 following clean image rebuild:
```json
{
  "model_version": "claims-triage-5e8ad77559b8",
  "threshold": 0.014,
  "prediction_fingerprint": "5e8ad77559b8ce2cf1b30f0e18e02c300b609535c4a288cac849860ffb2354b9",
  "holdout_auc": 0.922367,
  "trained_with": {"sklearn": "1.9.1"}
}
```
All 15 contract tests passed identically (`15 passed in 12.34s`).

### 4.2 Image Digest vs. Model Fingerprint
- **The Docker Image ID differs:** Rebuilding an image on another machine (or at another timestamp) changes tar layer headers and Unix file modification timestamps, modifying the SHA-256 Docker image digest.
- **The Model Fingerprint is bit-identical:** `/metadata` exposes the SHA-256 hash of predicted floating-point probabilities (`5e8ad77559b8...`). This proves that even though the outer container envelope has a new build hash, the inner ML system, decision boundary (`0.014`), and inferences remain bit-for-bit identical across machines.

---

## 5. Surprises and Negative Results

### 5.1 The Surprise
The sheer scale of the batching dividend: going from single requests to batch 50 yielded a **127× throughput increase** while maintaining a sub-160 ms tail latency ($p95$). It starkly exposed that ML serving bottlenecks in Python are almost entirely web framework, serialization, and memory allocation overheads rather than model compute.

### 5.2 The Negative Result
When developing `app.py`, an initial type assumption assigned `policy_tenure_months: int = Field(ge=0)`. During contract batch testing, real claims failed with HTTP 422: `Input should be a valid integer, got a number with a fractional part (input: 14.2)`. Real-world policy durations in insurance data are computed as fractional years/months (`14.2` months). Pydantic's strictness caught our premature schema assumption, requiring an immediate correction to `float`.

