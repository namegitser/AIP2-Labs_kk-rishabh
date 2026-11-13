# Contributions — Lab 9

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 9 | Signature |
|---|---|---|
| **Rishabh Gupta** | Bundle stage pipeline (`dvc.yaml`), FastAPI contract implementation (`app.py`), production multi-stage Dockerfile & allowlist `.dockerignore`, container benchmarking | Signed |
| **Krishnkant (namegitser)** | Part C load generation & benchmarking (`load.py`), Little's Law validation & queueing analysis, workload sizing & notes compilation | Signed |

---

## Detailed Task Breakdown

- **Part 0 (The Bundle):** Appended `operating_point` and `bundle` stages to `dvc.yaml`; executed `dvc repro` to generate `artifacts/bundle/model.joblib` and `artifacts/bundle/metadata.json`; pushed binary artifacts to DVC storage.
- **Part A (The Contract):** Extracted category literals from `data/claims/claims.parquet`; implemented Pydantic schemas `Claim` and `Batch` with strict bounds and `extra="forbid"`; implemented endpoints `/predict`, `/predict/batch`, `/ready`, `/health`, and `/metadata`; verified in-process contract suite (15/15 passed) and captured Swagger UI 422 evidence on target leak `assessor_note_length`.
- **Part B (The Image):** Built and audited naive Dockerfile (2.66 GB, root UID 0, leaked patient data); engineered production multi-stage `Dockerfile` (656 MB, unprivileged UID 10001, Python urllib healthcheck) with allowlist `Dockerfile.dockerignore` (320 B context); measured cold-start latency (~10.5 s); verified contract suite against container (15/15 passed).
- **Part C (Load, Latency & Batching):** Benchmarked single-request load across concurrency levels 1, 8, and 32; identified the knee at $c=1$; verified Little's Law ($N \approx \text{throughput} \times \text{mean latency}$); measured batching speedups at batches 10 and 50 (127× throughput gain); evaluated workload sizing against Aurora's 2,000 claims/day requirement.
- **Part D (Cross-Machine Rebuild & Verification):** Rebuilt container on secondary port 18002 (`claims-b`); validated contract suite (15/15 passed); verified bit-identical prediction fingerprint matching driver build while documenting image digest variation.
- **Report & Wrap-up:** Authored final analytical synthesis in `reports/lab09/report.md` covering all rubric criteria, tagged and pushed release `lab09`.

