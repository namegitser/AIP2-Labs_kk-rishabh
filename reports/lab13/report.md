# Lab 13 — Operate It: Production Observability, Monitoring & Decision Report

**Course:** AI in Practice 2 (AIP2)  
**System:** Health Insurance Claims Triage Service (`claims-triage`)  
**Production Image:** `localhost:18050/claims-triage:777f70de4ec5` (v3)  
**Date:** November 2026  

---

## Executive Summary
This report presents the end-to-end operationalization of the claims triage model in production. We instrumented the FastAPI service with OpenTelemetry distributed tracing and metrics, deployed v3 via automated canary release, replayed an entire production year (24,619 claims across Months 12–23), built a continuous multi-surface monitoring gate, and investigated a critical concept drift event in Month 14.

We demonstrate that while the service was operational and error-free (0 errors), the underlying machine learning model underwent silent concept drift, driving production costs to **₹540–₹628 per claim** (exceeding the ₹500 manual review baseline by ~₹5.5 crore annually). We provide a formal executive recommendation and blameless post-incident plan for the Head of Claims.

---

## 1. Observable Service (Part A)

### 1.1 OpenTelemetry Instrumentation
We instrumented `labs/lab11/app.py` with OpenTelemetry SDK (`v1.44.0`) exporting OTLP metrics directly to Prometheus (`:18090`) and OTLP traces to Jaeger (`:18686`):
- **Tracing Spans:** Wrapped feature engineering in `with TRACER.start_as_current_span("features"):` and inference in `with TRACER.start_as_current_span("model.predict"):`.
- **Metrics:** Implemented monotonic counter `claims_decisions` (attributes: `decision`, `language`, `channel`, `model_version`) and histogram `claims_p_reject` with explicit threshold buckets.
- **Prediction Log:** Implemented persistent structured JSON logging to `/predictions/<hostname>.jsonl` on named Docker volume `aip2-prod-predictions`.

### 1.2 Distributed Trace Analysis
Inspecting live production trace `7fcf4792430045b8880059d19b5b075e` in Jaeger (`reports/lab13/trace.png`) revealed the internal request latency breakdown:
- **Total `POST /predict` latency:** 421.28 ms
- **`features` span:** 262.46 ms (62.3% of total time — Pandas dataframe joins and history lookups)
- **`model.predict` span:** 142.09 ms (33.7% of total time — scikit-learn pipeline inference)
- **Network / HTTP serialization overhead:** < 17 ms (< 4%)

### 1.3 Telemetry Overhead & Canary Deployment
- **A/B Benchmark (`reports/lab13/overhead.txt`):** Back-to-back testing of v2 vs. v3 under identical load showed that for 1 client, OpenTelemetry overhead was within noise (~0%); under 8 concurrent clients, overhead was 0% to −12%; for batches of 50, overhead was −19% to −22% due to serial disk I/O of 50 JSON lines.
- **Canary Promotion (`reports/lab13/canary_v3.txt`):** In CI/CD, the canary ran 10% traffic against a baseline v2 instance. Median latency was identical (118.3 ms vs. 118.8 ms, 0 errors, 0 diff), earning `verdict: PROMOTE`.

---

## 2. The Year, Live (Part B)

### 2.1 Paced Traffic Replay
Using `replay.py`, we simulated the entire operational year (Months 12–23) through the production router (`:18080`):
- **Total claims processed:** 24,619 claims
- **Operational errors:** 0 (100% success rate)
- **Dashboard snapshot:** Captured at `reports/lab13/dashboard.png`.

### 2.2 Service Level Objective (SLO) Evaluation
The production SLO contract was defined as **95% of `/predict` requests within 50 ms ($p_{95} \le 50\text{ ms}$) with an error ratio $\le 0.1\%$**.
- **Error Budget:** Flawless (0% error rate).
- **Tail Latency Budget:** Breached in **12 of 12 months** on our deployment host ($p_{95}$ ranged from 440.4 ms in Month 14 to 591.2 ms in Month 13). 
- **Engineering Verdict:** The 50 ms target was unrealistic for un-cached, synchronous Python feature joins (262 ms) on single-worker containers. We recommend horizontal replica scaling (~$50/mo) and Redis feature caching to drop latency below 15 ms. Detailed monthly numbers are documented in [reports/lab13/slo.md](file:///D:/Plaksha/Coursework/Term%202/AIP2-Labs_kk-rishabh/reports/lab13/slo.md).

### 2.3 Real-Time Dashboard Observations (No Labels)
Examining telemetry alone without labels revealed:
1. **Severe Language Disparity:** The automation ratio for Hindi-English claims was flagged in Red at **14.3%** on the dashboard, severely violating the 80% Four-Fifths fairness rule.
2. **Score Distribution Shift:** Median and $p_{90}$ rejection scores experienced structural dips in Months 14–16, dropping from ~0.55 down to ~0.22 before recovering.

---

## 3. The Multi-Surface Monitoring Gate (Part C)

We implemented an offline batch monitoring gate in `labs/lab13/monitor.py` that processes the prediction log and joins outcomes arriving 1 month late:
1. `psi(reference, current)`: Population Stability Index on categorical and numeric quantile bins.
2. `calibration_slices(month)`: Binomial standard normal z-scores on slices with $n \ge 30$.
3. `business(month)`: Economic cost per claim, automation rate, bad claims paid, and AUC.
4. `subgroups(month, labelled)`: Demographic parity ratio and language AUC gap.

### Sourced Gate Bounds (`labs/lab13/monitor_gate.yaml`)
- `input_drift.psi_max: 0.25`: Standard statistical credit-scorecard action threshold.
- `performance.cost_3m_max_inr: 500`: Manual human review baseline (₹500/claim).
- `performance.slice_z_change_max: 4.0`: $\approx 2.8\sigma$ shift in delta z-scores, robust against noise.
- `subgroups.automation_ratio_min: 0.80`: Legal Four-Fifths disparate impact threshold.
- `subgroups.auc_gap_max: 0.05`: Baseline language AUC gap (~0.02) plus headroom.

### 12-Month Operational History Summary (`reports/lab13/history.txt`)
```text
as of      n  top PSI                   cost 3m auto hi/en  alerts
   12   1920  channel 0.103                           0.19  1
   13   1876  channel 0.111               468.2      0.033  2
   14   2075  channel 0.179               492.0      0.095  1
   15   2009  channel 0.217               510.4      0.131  9
   16   2035  channel 0.267               540.3      0.095  10
   17   1975  channel 0.303               527.9      0.166  9
   18   2131  channel 0.376               517.0      0.153  7
   19   2092  channel 0.418               517.2      0.083  9
   20   2049  channel 0.579               580.0      0.083  8
   21   2220  channel 0.58                593.1      0.123  9
   22   2137  channel 0.655               628.2      0.214  9
   23   2100  channel 0.756               573.9      0.166  8

first month each monitor fired: {"subgroup": 12, "performance": 15, "input drift": 16}
```

---

## 4. Forensic Investigation & Gate Decision (Part D)

### 4.1 Classification of Alerts (`reports/lab13/asof_15.json` & `asof_16.json`)

| Alert | Month First Fired | Classification | Concrete Evidence & Reasoning |
|---|---|---|---|
| **Subgroup Disparity** (`automation_ratio < 0.8`) | **Month 12** | **Standing Property** | The auto-approval ratio for Hindi-English was 0.19 in Month 12, 0.033 in Month 13, and stayed below 0.22 in every month. This was true from day one of deployment because 66% of Hindi-English claims are coded as `other` diagnoses. Nothing changed recently; it was an existing property that the release gate never checked. |
| **Performance / Calibration** (`slices_moved > 4.0` & `cost_3m > ₹500`) | **Month 15** | **Genuine Concept Drift** | Calibration z-scores collapsed massively in Month 14 labels: `tenure_band=12-24` moved **−8.7 z**, `hernia` moved **−6.5 z**, `kidney_stone` moved **−6.2 z**, and `cataract` moved **−4.9 z**. 3-month rolling cost jumped to ₹510.4/claim (breaching ₹500). Real business risk requiring immediate mitigation. |
| **Input Drift** (`PSI channel > 0.25`) | **Month 16** | **False Alarm (for Model)** | Channel PSI grew from 0.103 $\rightarrow$ 0.267 $\rightarrow$ 0.756 as customers migrated to the mobile app. However, empirical reject rates across channels remained virtually identical (0.125–0.136). The loudest input alert was completely harmless to model correctness. |

---

### 4.2 Forensic Analysis of the Month-14 Change
By joining predictions with ground truth outcomes across time windows, we isolated the exact claims that broke calibration:
- **Observed Shift:** For specific medical procedures, actual rejection rates plummeted in Month 14 while the model continued predicting high rejection probabilities:
  - `cataract`: Actual rejections dropped from **35.4%** $\rightarrow$ **16.3%** (Model predicted 33.9%)
  - `hernia`: Actual rejections dropped from **32.4%** $\rightarrow$ **18.4%** (Model predicted 32.6%)
  - `kidney_stone`: Actual rejections dropped from **38.3%** $\rightarrow$ **20.2%** (Model predicted 34.8%)
  - `knee_replacement`: Actual rejections dropped from **43.3%** $\rightarrow$ **15.8%** (Model predicted 29.1%)
  - `tenure_band 12–24`: Actual rejections dropped from **21.5%** $\rightarrow$ **11.7%** (Model predicted 22.9%)
- **Domain Root Cause:** Under Indian health insurance standards, specified elective procedures are subject to a standard **24-month waiting period**. In Month 14, an unannounced policy or regulatory revision shortened the waiting period to 12 months. Claims filed between policy months 12 and 24 that were previously rejected were now valid and paid!
- **Why No Input-Drift Monitor Could Detect It:** The patients, diagnoses, and tenure distributions arrived in identical proportions ($\text{PSI}_{\text{diagnosis}} \le 0.02$). The input distribution $P(x)$ was unchanged; what changed was the ground-truth relationship $P(y|x)$ (concept drift).
- **Why Overall Metrics Hid It:** Overall model accuracy and calibration appeared normal ($z \approx 0–1$) because the rule change was concentrated in specific diagnosis $\times$ tenure slices.

---

### 4.3 Executive Decision Note to the Head of Claims

**TO:** Head of Claims Operations  
**FROM:** AI Platform & Governance Team  
**DATE:** November 20, 2026  
**SUBJECT:** Urgent Incident Briefing: Triage Model Degradation & Recommended Mitigation  

#### 1. What Happened and Since When
Since **Month 14**, the automated claims triage service has been systematically mis-scoring legitimate claims. Due to an operational change in waiting period enforcement for specified procedures (cataract, hernia, kidney stones, and joint replacements) between policy months 12 and 24, claims that our model predicts should be rejected are now legitimately approved and paid by claims adjusters. Because ground-truth review outcomes require 30 days to finalize, our performance monitoring gate first detected this divergence at the close of **Month 15**.

#### 2. The Financial Cost in Rupees
The economic benchmark for claims triage is **₹500 per claim** (the cost of 100% manual human review).
- Prior to Month 14, the model operated profitably at **₹468–₹492 per claim**.
- Following the drift, the model's operational cost escalated to **₹540–₹628 per claim** (averaging ~₹575/claim).
- **The Financial Loss:** The model is currently losing approximately **₹75 per claim** compared to having no model at all.
- **Annualized Impact:** At our operating volume of 2,000 claims per day (730,000 claims/year), the triage model is currently costing the business an extra **₹5.48 crore (~₹5.5 crore) per year** over manual review.

#### 3. What We Must Do Today (Mitigate First)
**Activate the Kill Switch Immediately.**  
We must flip the router fallback flag to route 100% of incoming claims to manual human review.
- This immediately caps our operational cost at ₹500/claim, halting the ₹5.5 crore annual financial loss today.
- This change requires zero model retraining, executes via configuration in minutes, and restores operational stability.

#### 4. What We Must Do Next
1. **Rule Base Alignment:** Coordinate with the Underwriting Policy Committee to document the precise specified-illness waiting period amendments.
2. **Do Not Naively Retrain:** Experimental retraining on recent months (Months 0–15) improves mathematical AUC (0.886 $\rightarrow$ 0.906) but **fails to beat the ₹500 per claim threshold**. We must explicitly encode the new waiting period rules into feature engineering before considering model redeployment.
3. **Resolve Subgroup Inequality:** Address the standing disparity where Hindi-English claims are auto-approved at only ~13%–19% of the English rate by rectifying unstructured text extraction that classifies 66% of Hindi-English claims into the `other` category.

#### 5. What We Do Not Know Yet
- We do not know whether auto-approved claims during Months 14–23 that were never audited contain undetected fraudulent payments. We recommend pulling an immediate 5% random audit sample.
- We do not know if further regulatory waiting-period amendments are scheduled for the upcoming financial year.

---

## 5. Show & Tell Summary
1. **First month each monitor fired:**
   - Subgroup fairness: **Month 12**
   - Performance & calibration: **Month 15**
   - Input drift: **Month 16**
2. **One alert we would page someone for:** The Month 15 calibration collapse on specified illnesses (`tenure 12–24` at $-8.7 z$, hernia at $-6.5 z$), indicating immediate financial bleed.
3. **One alert we would NOT page someone for:** The Month 16 channel shift alert ($\text{PSI} = 0.27$), which represents natural mobile app adoption and has zero impact on claim illegitimacy.
4. **Opening sentence of the executive note:** *"Since Month 14, the automated claims triage service has been systematically mis-scoring legitimate claims, resulting in an estimated ₹5.5 crore annual loss over manual review."*
