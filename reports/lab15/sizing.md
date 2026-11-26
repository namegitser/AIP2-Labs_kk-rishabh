# Lab 15 — Hardware Sizing Sheet (`reports/lab15/sizing.md`)

## 1. Measured Uncached Throughput (`granite4` + `nomic-embed-text` on Intel i5-8265U CPU)

Both runs were executed with `AIRGAP_CACHE=0` and a fresh `aurora --force-recreate` restart before each run (`0` cache hits, `0` responses under 0.3 s):

| Concurrency | Questions | Errors | `p50` Latency | `p95` Latency | Throughput |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **1 client** | 15 | 0 | **24.53 s** | **35.64 s** | **134 questions/hour** |
| **4 clients** | 15 | 0 | **41.20 s** | **53.73 s** | **337 questions/hour** |

### Queueing vs. Concurrent Execution
- At `concurrency=4`, throughput scaled from **134 q/h $\rightarrow$ 337 q/h** (+151%) because Ollama overlapped prompt processing across CPU threads and Aurora handled RAG retrieval concurrently.
- However, **per-user latency nearly doubled** (`p50`: 24.53 s $\rightarrow$ 41.20 s; `p95`: 35.64 s $\rightarrow$ 53.73 s) due to CPU memory-bandwidth contention and internal request queueing.

---

## 2. Capacity Planning for 2,000 Questions / Day

- **Peak-Hour Assumption**: In an 8-hour insurance office workday, traffic is non-uniform; assuming **20% of daily volume arrives in the busiest hour**, peak demand is:
  $$2{,}000 \times 20\% = \mathbf{400\text{ questions/hour}}$$
- **Target Capacity (with 25% Safety Headroom)**:
  $$400 \times 1.25 = \mathbf{500\text{ questions/hour}}$$

### Machines Needed

| Hardware Tier | Measured Rate (at acceptable latency) | Machines Needed for 500 q/h Peak | Notes |
|---|---|---|---|
| **Intel i5-8265U CPU (12 GB, no GPU)** | **134 q/h** (1 client, 24.5 s p50) to **337 q/h** (4 clients, 41.2 s p50) | **2 to 4 machines** | 2 machines at 4-way concurrency (674 q/h max, ~41 s wait), or 4 machines at 1-way concurrency (536 q/h, ~24.5 s wait). |
| **Reference GPU / Apple Silicon (M4 Max)** | **600 q/h** (1 client, 5.6 s p50) / **385 q/h** (4 clients) | **1 machine** | A single dedicated GPU server handles the entire 2,000/day office workload with sub-6s response times. |

---

## 3. Cost Comparison: Local Hardware vs. Cloud API

- **Cloud API Baseline** (Module 1 measured rate: **\$0.0095 / question**):
  - Daily API cost: $2{,}000 \times \$0.0095 = \mathbf{\$19.00/\text{day}}$
  - Monthly API cost (22 working days): **\$418.00/month** ($\approx \mathbf{\$5{,}016/\text{year}}$)
- **Air-Gapped Local Hardware**:
  - Marginal API cost: **\$0.00/question**
  - A single ~\$1,500–\$2,000 mid-tier GPU server pays for itself in **under 5 months** of API savings, while satisfying DPDP/IRDAI data-residency requirements with zero external data egress.
