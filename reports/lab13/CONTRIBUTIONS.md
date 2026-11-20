# Contributions — Lab 13: Operate It

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 13 | Signature |
|---|---|---|
| **Rishabh Gupta** | OpenTelemetry dependency pinning (`pyproject.toml`, `uv.lock`), `labs/lab11/app.py` instrumentation (`telemetry.setup`, custom spans, `claims_decisions` counter, `claims_p_reject` histogram, prediction logging), Dockerfile updates, A/B overhead measurement (`ab.sh`), canary v3 verification, live Jaeger trace capture (`trace.png`), Part C monitor functions (`psi`, `subgroups`), gate sourcing in `monitor_gate.yaml`, report authoring | Signed |
| **Krishnkant (namegitser)** | Observability stack management (`observe.py up` for Prometheus, Jaeger, Grafana), Part B replay execution (`replay.py`), live Grafana dashboard capture (`dashboard.png`), monthly SLO evaluation (`reports/lab13/slo.md`), Part C monitor functions (`calibration_slices`, `business`), history table verification (`history.txt`), forensic month-14 analysis, Head of Claims executive decision note | Signed |

---

## Detailed Task Breakdown

- **Setup (§0):** Started Prometheus (`:18090`), Jaeger (`:18686`), and Grafana (`:18300`) with preloaded `Claims triage — production` dashboard using `observe.py up`. Pinned OpenTelemetry dependencies (`opentelemetry-sdk==1.44.0`, `opentelemetry-exporter-otlp-proto-http==1.44.0`, `opentelemetry-instrumentation-fastapi==0.65b0`) in `pyproject.toml` and updated `uv.lock`.
- **Part A — Observable Service (§1):**
  - Copied and read `telemetry.py` into `labs/lab11/`.
  - Instrumented `labs/lab11/app.py` with OpenTelemetry metrics, custom spans around feature computation and inference, and structured prediction logging to `/predictions/<hostname>.jsonl`. Verified 22/22 unit tests passed.
  - Updated `labs/lab11/Dockerfile` to create `/predictions` with ownership `app` and whitelisted `telemetry.py` in `.dockerignore`.
  - Built local image `claims:v3` and benchmarked back-to-back against v2 via `ab.sh`, measuring overhead across 1 client, 8 clients, and batch 50 (`reports/lab13/overhead.txt`).
  - Committed and pushed v3 (`777f70d`); CI canary verified parity (p50 118.3ms vs 118.8ms) and promoted to production (`reports/lab13/canary_v3.txt`).
  - Captured live Jaeger trace screenshot showing `features` (262ms) and `model.predict` (142ms) spans (`reports/lab13/trace.png`).
- **Part B — The Year, Live (§2):**
  - Cleared test logs from Docker volume `aip2-prod-predictions`.
  - Replayed 24,619 claims across Months 12–23 at 15s/month through the router with 0 errors (`reports/lab13/replay.txt`).
  - Captured live Grafana dashboard screenshot across the entire replay time window (`reports/lab13/dashboard.png`).
  - Evaluated the $p_{95} \le 50\text{ ms}$ SLO month by month, analyzed architectural trade-offs, and recorded two telemetry-only shifts in `reports/lab13/slo.md`.
- **Part C — Three Monitors (§3):**
  - Implemented the four core monitor functions in `labs/lab13/monitor.py`:
    - `psi()`: Population Stability Index for categorical/boolean and numeric quantile bins.
    - `calibration_slices()`: Binomial standard normal z-scores for slices with $n \ge 30$.
    - `business()`: Lab 8 economic cost per claim in rupees, automation rate, bad claims paid, and AUC.
    - `subgroups()`: Four-fifths language automation disparity ratio and language AUC gap.
  - Verified all 6/6 unit tests passed in `test_monitors.py` (7.63s) and verified clean linting.
  - Populated `labs/lab13/monitor_gate.yaml` with five sourced bounds.
  - Fetched 24,619 decisions and executed `monitor.py history`, generating `reports/lab13/history.txt` matching the reference checkpoint (`subgroup: 12, performance: 15, input drift: 16`).
- **Part D — Gate & Decision (§4):**
  - Generated `reports/lab13/asof_12.json`, `asof_15.json`, and `asof_16.json`.
  - Classified all triggered alerts into *drift*, *standing*, and *false alarm*.
  - Identified the Month-14 root cause: a regulatory/policy reduction in the waiting period for specified elective procedures (cataract, hernia, kidney stone, joint replacement) from 24 to 12 months.
  - Authored a one-page executive decision note to the Head of Claims demonstrating an annual financial loss of ₹5.5 crore over manual review and recommending immediate activation of the kill switch.
- **Synthesis & Release:** Compiled `reports/lab13/report.md`, maintained `reports/lab13/agent_log.md`, tagged official release `lab13`, and pushed to GitHub.
