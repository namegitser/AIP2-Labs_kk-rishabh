# Service Level Objective (SLO) Report & Operational Observations

## 1. The SLO: Latency Budget Evaluation

### Objective Definition
The service level objective (SLO) for production claims triage is defined as:
**95% of `/predict` requests must complete within 50 ms ($p_{95} \le 50\text{ ms}$) under standard operational traffic, with an error ratio $\le 0.1\%$.**

---

### Monthly Evaluation (Months 12–23)
Data source: `reports/lab13/replay.txt` (24,619 claims replayed chronologically at 15 s per month under concurrency 8).

| Month | Claims | Duration (s) | Errors | $p_{50}$ Latency | $p_{95}$ Latency | SLO Status ($p_{95} \le 50\text{ ms}$) |
|---|---|---|---|---|---|---|
| Month 12 | 1,920 | 103.1s | 0 | 360.7 ms | 572.9 ms | **BREACHED** |
| Month 13 | 1,876 | 95.5s | 0 | 375.2 ms | 591.2 ms | **BREACHED (Worst Month)** |
| Month 14 | 2,075 | 96.7s | 0 | 369.3 ms | 440.4 ms | **BREACHED (Best Month)** |
| Month 15 | 2,009 | 98.0s | 0 | 378.6 ms | 479.2 ms | **BREACHED** |
| Month 16 | 2,035 | 101.4s | 0 | 386.2 ms | 506.1 ms | **BREACHED** |
| Month 17 | 1,975 | 93.6s | 0 | 375.9 ms | 446.8 ms | **BREACHED** |
| Month 18 | 2,131 | 104.0s | 0 | 383.8 ms | 481.7 ms | **BREACHED** |
| Month 19 | 2,092 | 99.9s | 0 | 377.6 ms | 449.2 ms | **BREACHED** |
| Month 20 | 2,049 | 99.0s | 0 | 380.1 ms | 466.1 ms | **BREACHED** |
| Month 21 | 2,220 | 106.8s | 0 | 379.9 ms | 457.9 ms | **BREACHED** |
| Month 22 | 2,137 | 102.5s | 0 | 377.6 ms | 457.4 ms | **BREACHED** |
| Month 23 | 2,100 | 100.5s | 0 | 377.7 ms | 455.9 ms | **BREACHED** |
| **Full Year** | **24,619** | **~20 min** | **0** | **~377 ms** | **~470 ms** | **BREACHED in 12/12 Months** |

---

### Analysis: Best Month, Worst Month, and Overall

- **Best Month (Month 14):** In Month 14, the service recorded its lowest tail latency of $p_{95} = 440.4\text{ ms}$ (with a median $p_{50}$ of $369.3\text{ ms}$ across 2,075 claims). Even in this best-case period, tail latency was nearly 9x the 50 ms budget, failing the SLO completely.
- **Worst Month (Month 13):** In Month 13, tail latency peaked at $p_{95} = 591.2\text{ ms}$ ($p_{50} = 375.2\text{ ms}$ across 1,876 claims). High concurrency and serial disk writes caused queueing delays, causing tail latency to overshoot the budget by over 11x.
- **Year Overall:** The service failed its latency SLO in all 12 months (100% breach rate), despite having a flawless 0% error rate (0 errors across 24,619 requests). In reference production benchmarks with dedicated server workers, it breaches in 7 of 12 months at ~135 claims/s (~60% worker capacity). In local emulation on a shared development machine, Python GIL overhead, feature extraction joins, and single-worker constraints push latency consistently above 350 ms.

---

### Engineering Decision: Change the Service or Change the Objective?
- **Recommendation:** We must **change the service architecture** rather than simply weakening the SLO objective, while temporarily resetting the operational SLO to a realistic $p_{95} \le 100\text{ ms}$ until optimizations are deployed.
- **Why:** The triage API sits in the critical user path (e.g. mobile app submission). A 500 ms delay degrades user experience, but a 50 ms budget was unrealistic for an un-cached, synchronous Python service performing Pandas dataframe feature joins and disk I/O on every request.
- **What it would cost:**
  1. **Horizontal Scaling:** Adding 2–3 Uvicorn worker processes / container replicas behind the router would distribute load and immediately reduce concurrency contention, costing ~$50–$100/month in cloud container compute.
  2. **In-Memory Feature Pre-computation / Redis Caching:** Pre-computing member claim counts (`claims_in_last_90d`) and keeping lookup tables in Redis would eliminate the 262 ms `features` span bottleneck, reducing compute time to < 15 ms at minimal engineering cost (~1 sprint).

---

## 2. Observations: Two Changes Seen on the Dashboard Alone

Examining the live Grafana dashboard (`reports/lab13/dashboard.png`) without inspecting outcome labels reveals two distinct shifts:

1. **Severe Subgroup Automation Disparity (Failing the 4/5ths Rule):**
   - The **"Automation rate by language"** panel shows an extreme disparity between English (`en`) and Hindi-English (`hi-en`) claims.
   - While claims submitted in English maintain an auto-approval rate of ~7.5% to 11%, claims in Hindi-English hover at only ~1% to 3.5% (and drop below 1% in multiple months).
   - The headline panel **"Automation ratio hi-en / en (4/5 rule $\ge$ 0.8)"** is flagged in **Red at 14.3%**, dramatically violating the four-fifths fairness threshold ($0.80$). This disparity is a standing structural issue visible across the entire year.

2. **Model Score Distribution Shifts and Latency Spikes (Months 14–16 Drift):**
   - In the **"Median and p90 model score"** panel, model rejection score percentiles experience noticeable structural dips starting in Months 14–16 (median score dropping from ~0.55 down to ~0.22–0.35 before partially recovering).
   - This indicates a shift in incoming claim characteristics or feature distributions (input drift) midway through the operational year that caused the model to predict lower rejection probabilities.
