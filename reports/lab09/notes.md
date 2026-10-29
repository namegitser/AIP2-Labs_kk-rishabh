# Lab 9 notes

## Part C · Load

All numbers from `load.txt`: one uvicorn worker in `claims:lab09`, measured from
inside the course container against `host.docker.internal:18001`, 15 s per run,
closed loop, 0 errors in every run.

| Mode | Concurrency | Requests | Claims/s | p50 ms | p95 ms | p99 ms | Mean ms |
|---|---|---|---|---|---|---|---|
| single `/predict` | 1 | 766 | **51.0** | 17.5 | 22.7 | 31.3 | 19.6 |
| single `/predict` | 8 | 646 | 42.8 | 184.6 | 228.1 | 251.2 | 186.5 |
| single `/predict` | 32 | 553 | 36.3 | 877.1 | 1,147.7 | 1,214.4 | 877.1 |
| batch of 10 | 4 | 588 | 390.6 | 102.1 | 121.5 | 144.2 | 102.3 |
| batch of 50 | 4 | 483 | **1,598.3** | 108.2 | 253.6 | 435.4 | 125.0 |

---

### 3.2 · C2 · The knee

**Where it is.** The knee is where adding clients stops buying throughput and
only buys latency. On this laptop it is **at c = 1 or below**: the service is
already saturated with a single client.

| Concurrency | Claims/s | Change | p95 ms | Change |
|---|---|---|---|---|
| 1 → 8 | 51.0 → 42.8 | **−16%** | 22.7 → 228.1 | **×10** |
| 8 → 32 | 42.8 → 36.3 | **−15%** | 228.1 → 1,147.7 | **×5** |

Throughput does not just flatten, it **falls**, while p95 grows roughly in
proportion to the number of clients. Every extra client is waiting in a queue,
not being served.

**Little's law** (concurrency = throughput × mean latency) holds on my numbers
almost exactly. In a closed loop each worker always has one request in flight,
so the law has to hold, and it does:

| c | Throughput (req/s) × mean latency (s) | Result |
|---|---|---|
| 1 | 51.0 × 0.0196 | **1.00** |
| 8 | 42.8 × 0.1865 | **7.98** |
| 32 | 36.3 × 0.877 | **31.8** |

What it means: once the server is saturated at ~40–50 requests/s, the mean
latency is forced to be about `c ÷ throughput`. With 32 clients that is
32 ÷ 36 ≈ 0.88 s, so latency is set by the queue length, not by the model. More
clients can only make it worse.

**Different from the reference.** The reference's throughput *rose*
(61 → 81 → 114 claims/s) and its knee was between c = 1 and c = 8. Mine falls
from the start. My hypothesis, **not tested**: scikit-learn scores each request
with several OpenMP threads, so concurrent requests compete for the same CPU
cores and the contention costs more than the parallelism gains. Stretch 5
(`ENV OMP_NUM_THREADS=1`, re-run back to back with the old image) is the
experiment that would confirm or reject this. Laptop load during the run
(WSL, Docker Desktop, other apps) may also contribute.

---

### 3.3 · C3 · Batching

**The result.** Batching changes throughput by more than an order of magnitude
*and* lowers the tail latency:

| | Claims/s | vs single c = 1 | p95 ms |
|---|---|---|---|
| single, c = 1 | 51.0 | 1× | 22.7 |
| single, c = 32 | 36.3 | 0.7× | 1,147.7 |
| batch 10, c = 4 | 390.6 | **7.7×** | 121.5 |
| batch 50, c = 4 | 1,598.3 | **31×** (44× vs c = 32) | 253.6 |

**Why: what a request costs.** Every request pays a **fixed cost** no matter how
many claims it carries: the HTTP round trip, parsing the JSON, Pydantic
validating the body, building a pandas DataFrame, and one `predict_proba` call
with its thread start-up. Scoring one more row in an already-built DataFrame is
cheap by comparison.

- Single requests pay the fixed cost **once per claim**.
- A batch of 50 pays it **once per 50 claims**.

Per claim, from the mean latencies: a single request costs **19.6 ms** of
service time; in a batch of 50 each claim costs 125.0 ÷ 50 = **2.5 ms**.

**Why p95 is also lower.** Latency here is mostly queueing (C2). 32 single
clients keep 32 requests in the queue; 4 batch clients keep only 4. Fewer,
bigger requests means a shorter queue, so even though each batch request does
more work, its p95 (254 ms) is a fifth of 32 single clients' (1,148 ms) while
moving 44× the claims. Little's law still holds for the batches:
39.1 req/s × 0.102 s = 4.0 (batch 10) and 32.0 req/s × 0.125 s = 4.0
(batch 50).

**Limits.**
- Diminishing returns: 1 → 10 gave 7.7×, 10 → 50 gave another 4.1×. Once the
  fixed cost is shared across many claims, per-claim work dominates.
- The contract caps a batch at 500 claims (422 above that), so one caller
  cannot occupy the service.
- **An oddity:** batch 50 has the same p50 as batch 10 (108 vs 102 ms) but a
  much higher p95/p99 (254/435 vs 122/144 ms). A few slow outliers, possibly
  laptop noise. Not re-measured; a back-to-back rerun would tell.
- Batching only helps a caller who **already has** many claims. It suits
  back-office jobs (re-scoring a backlog overnight), not live claims, which
  arrive one at a time. Waiting to fill a batch of 50 at Aurora's live rate
  (C4) would take ~36 minutes.

---

### 3.4 · C4 · The real workload

**Aurora's traffic.** 2,000 claims a day ÷ 86,400 s = **0.023 claims/s**, about
one claim every 43 seconds.

**How long to clear a day's claims**, on this laptop, one service, one worker:

| Mode | Time for 2,000 claims |
|---|---|
| one at a time (51 claims/s) | 2,000 ÷ 51 ≈ **39 s** |
| batches of 50 (1,598 claims/s) | 2,000 ÷ 1,598 ≈ **1.3 s** |

**Headroom.** 51 ÷ 0.023 ≈ **2,200×** more capacity than Aurora needs, even
one at a time, even on a laptop where throughput falls under load. The service
is busy about **0.05%** of the day.

**What that means.** Live claims should be sent to `/predict` one at a time as
they arrive: each gets a decision in ~20 ms and nothing queues. Batching,
more workers, replicas or a GPU would all be optimising a bottleneck that does
not exist.

**The sentence to my manager** *(draft, rewrite in your own words)*:

> One copy of the service can score a whole day's claims in under a minute, so
> speed is not a problem and we should not spend next week on it. The effort
> belongs on the decision threshold: Lab 8 showed it decides whether the model
> saves money or costs crores, and at our current threshold the saving is too
> small to rely on.
