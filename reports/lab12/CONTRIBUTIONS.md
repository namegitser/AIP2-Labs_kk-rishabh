# Contributions — Lab 12: Ship It Continuously

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 12 | Signature |
|---|---|---|
| **Rishabh Gupta** | Environment setup, runner registration inside container, Part A pipeline formulation (`ci.yml`, `gate.yaml`), first green run, Part B red builds 3 & 4 (test leak & eval gate), Part C noise analysis & Canary Judge design, Part D rollback drill & report synthesis | Signed |
| **Krishnkant (namegitser)** | Docker registry & router stack configuration, Part B red builds 1 & 2 (lint & reproduce), Canary Judge implementation (`labs/lab12/canary_check.py`), live canary test execution & regression simulation, stress test & Nginx logs analysis | Signed |

---

## Detailed Task Breakdown

- **Setup & Runner (§0):** Initialized the production stack via `deploy.py up` (registry on port 18050, Nginx router on port 18080). Configured and registered the self-hosted GitHub Actions runner inside `aip2-dev-1`, labelled `aip2`. Pinned Ruff linting configurations in `pyproject.toml`.
- **Part A — The Pipeline (§1):** Authored `.github/workflows/ci.yml` defining all 6 jobs: `lint`, `reproduce`, `test`, `eval-gate`, `image`, and `deploy`. Created `labs/lab12/gate.yaml` with four sourced bounds. Pushed commit `ec46e02` and obtained the first full green CI run in 5m 32s (`reports/lab12/first_green.png`).
- **Part B — Red Builds (§2):** Authored and documented four sequential red builds, each stopped by a different CI stage:
  - *Red 1 (`lint`):* Unused import; stopped in 21 s.
  - *Red 2 (`reproduce`):* Modified `params.yaml` without `dvc repro`; `same_model.py` tripped in 49 s.
  - *Red 3 (`test`):* Temporal data leak in `features.py`; pytest failed in 38 s.
  - *Red 4 (`eval-gate`):* `learning_rate: 0.5` passed all tests but tripped AUC floor (0.8924 < 0.905); stopped in 2m 12s. Reverted all cleanly (`reports/lab12/red_builds.md`).
- **Part C — The Canary (§3):** Executed 5 noise trial runs (`reports/lab12/noise.txt`), proving why Canary must compare against Baseline rather than Stable. Implemented the 4 rules of `judge()` in `labs/lab12/canary_check.py`. Promoted first release (`a4c4846`). Injected latency regression in Step 3.3; verified Canary caught the regression ($701\text{ ms} > 232\text{ ms}$) and rolled back in 1.7 s (`reports/lab12/canary_caught.txt`). Restored clean code in Step 3.4 and promoted release (`reports/lab12/promoted.txt`).
- **Part D — Rollback Drill (§4):** Timed emergency local rollback at 8.1 s (`reports/lab12/rollback.txt`) vs CI/CD git revert at 192 s (`reports/lab12/revert.txt`). Conducted 60-second stress test under 8 concurrent workers during dual rollbacks, serving 1,267 requests with 0 dropped requests (`reports/lab12/load_during_release.txt`).
- **Deliverables & Report:** Authored `reports/lab12/report.md`, maintained `reports/lab12/agent_log.md`, tagged official release `lab12`, and pushed to GitHub.
