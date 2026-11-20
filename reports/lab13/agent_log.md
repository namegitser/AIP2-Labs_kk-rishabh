# Agent Log — Lab 13: Operate It

| # | Part | Agent + model | Task (one line) | Start | Done at | Wall min | Tokens in / out | Cost | Tests green? (rerun by you) | Accepted as-is / changed / rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Setup (§0) | Antigravity (Gemini 2.5 Pro) | Start Prometheus, Jaeger, Grafana via `observe.py up`; pin OTel dependencies in `pyproject.toml` & `uv.lock` | 19 Nov 2026 | 19 Nov 2026 | 15m | not recorded | not recorded | stack up & healthy | accepted |
| 2 | Part A (§1.1) | Antigravity (Gemini 2.5 Pro) | Instrument `app.py` with custom spans, metrics counters/histograms, and prediction logging | 19 Nov 2026 | 19 Nov 2026 | 25m | not recorded | not recorded | 22/22 tests passed | accepted |
| 3 | Part A (§1.2-1.3) | Antigravity (Gemini 2.5 Pro) | Update Dockerfile, build `claims:v3`, benchmark v2 vs v3 overhead with `ab.sh` into `overhead.txt` | 19 Nov 2026 | 19 Nov 2026 | 20m | not recorded | not recorded | verified in noise / -12% | accepted |
| 4 | Part A (§1.4) | Antigravity (Gemini 2.5 Pro) | Push commit `777f70d`; CI canary verified parity (118.3ms vs 118.8ms) and promoted to prod (`canary_v3.txt`) | 19 Nov 2026 | 19 Nov 2026 | 15m | not recorded | not recorded | CI green, verdict: PROMOTE | accepted |
| 5 | Part A (§1.5) | Antigravity (Gemini 2.5 Pro) | Send traffic with `load.py`; capture live Jaeger trace screenshot into `reports/lab13/trace.png` | 19 Nov 2026 | 19 Nov 2026 | 20m | not recorded | not recorded | trace verified (features 262ms, model 142ms) | accepted |
| 6 | Part B (§2.1) | Antigravity (Gemini 2.5 Pro) | Clear test logs; replay 24,619 claims across 12 months with `replay.py` (`replay.txt`); capture `dashboard.png` | 20 Nov 2026 | 20 Nov 2026 | 25m | not recorded | not recorded | 24,619 claims, 0 errors | accepted |
| 7 | Part B (§2.2-2.3) | Antigravity (Gemini 2.5 Pro) | Author `reports/lab13/slo.md` evaluating monthly SLO budget breaches and recording 2 telemetry shifts | 20 Nov 2026 | 20 Nov 2026 | 15m | not recorded | not recorded | 12/12 months evaluated | accepted |
| 8 | Part C (§3.1-3.4) | Antigravity (Gemini 2.5 Pro) | Implement `psi`, `calibration_slices`, `business`, and `subgroups` in `labs/lab13/monitor.py` | 20 Nov 2026 | 20 Nov 2026 | 30m | not recorded | not recorded | 6/6 tests passed in 7.63s | accepted |
| 9 | Part C (§3.5-3.6) | Antigravity (Gemini 2.5 Pro) | Populate `monitor_gate.yaml` with sourced bounds; fetch 24,619 logs and generate `history.txt` | 20 Nov 2026 | 20 Nov 2026 | 15m | not recorded | not recorded | matches reference checkpoint | accepted |
| 10 | Part D (§4.1-4.2) | Antigravity (Gemini 2.5 Pro) | Generate `asof_*.json` reports; classify alerts; conduct forensic analysis on Month-14 waiting period change | 20 Nov 2026 | 20 Nov 2026 | 20m | not recorded | not recorded | concept drift isolated | accepted |
| 11 | Part D (§4.3) & Synthesis | Antigravity (Gemini 2.5 Pro) | Author Head of Claims executive note in rupees, `reports/lab13/report.md`, `CONTRIBUTIONS.md`, tag `lab13` | 20 Nov 2026 | 20 Nov 2026 | 25m | not recorded | not recorded | all deliverables verified | accepted |

**What a reviewer should check in the agent's code:**
- `labs/lab11/app.py`: Telemetry is conditionally active via `telemetry.setup(app)`. Spans `"features"` and `"model.predict"` accurately time inner phases without leaking secrets. Prediction logging writes full feature vectors with model version and claim IDs.
- `labs/lab13/monitor.py`:
  - `psi()` safely handles unseen categories and zeroes through $10^{-4}$ flooring. Decile binning clips extremes into outer bins.
  - `calibration_slices()` correctly calculates binomial variance $\sum p(1-p)$ and returns $z = (\text{observed} - \text{expected})/\sigma$, skipping small slices ($n < 30$).
  - `business()` evaluates review cost (₹500) and false auto-approval losses, correctly returning economic cost per claim.
  - `subgroups()` computes language automation ratio and AUC gap without requiring outcomes for day-1 checks.
- `labs/lab13/monitor_gate.yaml`: Sourced bounds match statistical theory and economic business reality.
- `reports/lab13/report.md`: Integrates all telemetry numbers, monthly SLO tables, alert classifications, and the ₹5.5 crore annual loss executive calculation.
