# Lab 15 — The Air-Gapped Stack Report

**Host Machine:** Intel Core i5-8265U (4C/8T), 12 GB RAM, Integrated Intel UHD 620, Windows 10  
**Air-Gapped Models:** `ollama/granite4` (answering) + `ollama/nomic-embed-text` (embeddings)

---

## 1. Architecture & Isolation (`Part A`)

Aurora operates inside a 3-container sealed Docker Compose architecture ([diagram.png](diagram.png)):
- **`airgap` network (`internal: true`)**: Hosts `aurora` (`uvicorn :8000`) and `egress` (`egress_log.py :18888`) with **no route to the internet**.
- **`outside` network**: Bridges host traffic strictly through `gateway` (`nginx:1.29-alpine`), which is the **only container publishing a host port (`0.0.0.0:18100->8000/tcp`)**. `aurora` cannot publish a port because it sits exclusively on the internal `airgap` network.
- **First vs. Second Question (`A2`)**: Q1 took **81.84 s** because it built the 237-chunk vector index (`index_built: false -> true`) and cold-loaded `granite4`. Q2 took **34.83 s** (2.3× faster) with `cost_usd: 0.0`.

---

## 2. Security Seal Audit (`Part B`)

All four containment tests were executed and logged in [seal_tests.md](seal_tests.md) and [egress.jsonl](egress.jsonl):

| Test | What Was Attempted | Result | Proof / Fix |
|---|---|---|---|
| **B1 · Network** | DNS, raw IP (`8.8.8.8`), and HTTPS proxy from inside `aurora` | All 3 failed | `gaierror`, `Network is unreachable`, `403 Forbidden` + logged in `egress.jsonl`. |
| **B2 · Libraries** | `import litellm` without `LITELLM_LOCAL_MODEL_COST_MAP` | Attempted GitHub fetch | Blocked (`403`) & logged `raw.githubusercontent.com:443`. Setting `=True` silenced it. |
| **B3 · API Model** | Pointed `aurora` at Gemini | 503 (no log) $\rightarrow$ 403 (logged) | Without a key, failed locally; with `GEMINI_API_KEY=dummy`, logged & blocked `403`. |
| **B4 · Runtime Leak** | Called `ollama/minimax-m2.5:cloud` through permitted `gateway:11434` | **Leaked to Ollama Cloud** (`Unauthorized`, 0 egress logs) | **Fixed:** Restarted host Ollama with `OLLAMA_NO_CLOUD=1`; Ollama now refuses locally (`ollama cloud is disabled`). |

---

## 3. Quality Delta (`Part C`)

Evaluated all 45 golden RAG questions inside the air-gap (`granite4`), graded by `gemini-3.5-flash-lite` outside the air-gap (Note: `eval-api` hit Google's 1,000/day free-tier embedding cap, so `granite4` is compared against the official Module 1 API reference row):

| Metric | Cloud API (Reference) | Air-Gapped (`granite4`) | Delta |
|---|:---:|:---:|:---:|
| **Correctness** | **0.775** | **0.613** | -0.162 |
| **Faithfulness** | 0.933 | **0.689** | -0.244 |
| **Citation Validity / Hit** | — | **1.000 / 1.000** | 100% grounded citations |
| **Refusal Precision** | 0.625 | **0.429** | 7 declines (3 unanswerable + 4 false alarms) |
| **Median Latency (`p50`)** | ~1.5 s | **26.2 s** | CPU execution |

- **Where Local Loses (`C2`)**: `granite4` performs well on direct `single_hop` lookups (69.4% correctness, 83.3% faithfulness), but struggles on `paraphrase` (50.0%) and `trap_archived` (33.3%), and falsely declined 4 answerable questions (`Q08`, `Q23`, `Q30`, `Q42`).
- **Evaluation Limitations (`C4`)**: (1) Grading used a cloud judge (`eval-judge`), which cannot be used on real private customer data; (2) single-threaded evaluation hides concurrent contention; (3) the 0.613 score reflects a 3.3B CPU model, not an 8B/14B GPU deployment.

---

## 4. Hardware Sizing (`Part D`)

From [sizing.md](sizing.md) (`AIRGAP_CACHE=0`, uncached):
- **1 client**: **134 q/h** (`p50 = 24.53 s`, `p95 = 35.64 s`)
- **4 clients**: **337 q/h** (`p50 = 41.20 s`, `p95 = 53.73 s`)
- **2,000 questions/day (500 q/h peak with 25% headroom)**: Requires **2–4 CPU laptops** OR **1 dedicated GPU server** (which pays back its hardware cost in ~5 months vs. \$19/day in API fees).
