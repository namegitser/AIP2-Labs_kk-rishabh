# Contributions — Lab 8

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 8 | Signature |
|---|---|---|
| **Rishabh Gupta** | Environment setup, Git & GitHub integration, pipeline execution, reproducibility analysis | Signed |
| **Teammate 1** | Initial repo creation, data configuration, MLflow experiment logging | Signed |
| **Teammate 2** | Code review, operating point verification, report compilation | Signed |

---

## Detailed Task Breakdown

- **Part 0 & Pre-lab:** Cloned team repo, configured `.gitignore` for data safety, initialized Docker container and pinned environment.
- **Part A (The Handover):** Documented four-part artifact inventory; ran `rebuild.py` measuring 270 decision flips and explaining `n_iter` variation; implemented permutation importance in `inspect_supplied.py` proving `assessor_note_length` leak (+0.4417 AUC drop).
- **Part B (Reproducible Training):** Configured `params.yaml` with `random_state: 42` and removed leak; wrote `train.py` with deterministic primary-key sorting (`claim_id`); proved bit-identical reproducibility across runs, threads, and row shuffling.
- **Part C (Versioning):** Tracked data with DVC, built automated `dvc.yaml` pipeline, verified with clean clone (`/tmp/clone`), and compared experiments in MLflow.
- **Part D (The Operating Point):** Implemented cost function in `operating_point.py`; proved default 0.5 threshold costs 12.7× more than having no model; identified cost-optimal threshold (0.015) saving ₹17.3 lakh/yr.

