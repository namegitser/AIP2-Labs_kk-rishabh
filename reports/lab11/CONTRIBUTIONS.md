# Contributions — Lab 11: The Skew

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 11 | Signature |
|---|---|---|
| **Rishabh Gupta** | Environment setup, Part A inspection of `batch_job.sql`, point-in-time definition & `features.py` implementation, Part B damage analysis, Part C DVC pipeline integration | Signed |
| **Krishnkant (namegitser)** | Part D v2 microservice implementation (`app.py`), Dockerfile & volume architecture, test guard suite (`test_no_skew.py`), red demos execution, report drafting | Signed |

---

## Detailed Task Breakdown

- **Part A (Discover):** Read and deconstructed the warehouse nightly extract script (`batch_job.sql`) and `data/claims/DATA_CARD.md`. Identified the 181-day bidirectional window and self-count flaw. Penned the definitive plain-language specification in `features.py` and implemented the NumPy point-in-time calculation for `claims_in_last_90d()`. Executed `skew_report.py --compare` confirming 100% row disagreement, 22.4% future leakage beyond the self-count, and an honest mean of 0.266 vs 1.533 in batch (`reports/lab11/compare.txt`).
- **Part B (The Damage):** Evaluated the un-retrained Lab 8 model against the true point-in-time feature. Measured degradation at the cost-optimal threshold (0.014), where AUC dropped from 0.9224 to 0.8984 (+₹1.22 crore/year). Evaluated damage at the F1-optimal threshold (0.225 / 0.194), uncovering a catastrophic ₹152.20 crore/year loss due to 73 additional fraudulent claims slipping through undetected (`reports/lab11/damage_cost_opt.txt`, `damage_second_threshold.txt`).
- **Part C (One Definition):** Introduced the `features` stage into `dvc.yaml` to materialize `artifacts/features/claims_features.parquet` and `artifacts/features/history.parquet`. Wired `train` dependencies and updated `labs/lab08/params.yaml`. Retrained the model with `dvc repro`, achieving a genuine holdout AUC of 0.9138 and establishing the updated cost-optimal threshold of 0.017 (`operating_point_v2.txt`). Computed 95% bootstrap intervals across 1,000 resamples (`bootstrap.txt`).
- **Part D (v2 Service & Skew Guards):** Refactored `app.py` into v2, stripping `claims_in_last_90d` from client payloads and computing it dynamically on arrival from `history.parquet` mounted via read-only Docker volume `claims-history`. Built production container `claims:lab11` and verified contract test suites in-process (18/18 passed in `contract_v2_inprocess.txt`) and against the live container (18/18 passed in `contract_v2_container.txt`). Engineered 4 defensive regression guards in `test_no_skew.py` (`guards.txt`) and proved each guard fails on intentional tampering (`red_demos.txt`).
- **Synthesis & Wrap-up:** Authored comprehensive analytical synthesis in `reports/lab11/report.md`, maintained `reports/lab11/agent_log.md`, tagged official release `lab11`, and pushed to GitHub.
