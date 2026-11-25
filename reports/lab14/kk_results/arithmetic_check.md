# Part A2: T8 Memory Arithmetic

The estimate is the sum of approximate model-weight storage and an
all-attention-layer KV cache at 8,192 context tokens. The percentage below is
`(measured resident - estimate) / estimate`; a positive value means the
estimate was low.

| Ollama model | Quantization | Weights estimate | KV estimate | Total estimate | Resident | Difference |
|---|---|---:|---:|---:|---:|---:|
| `granite4:latest` | Q4_K_M | 2.06 GB | 0.67 GB | 2.73 GB | 2.94 GB | +7.7% |
| `qwen3.5:2b-q4_K_M` | Q4_K_M | 1.14 GB | 0.40 GB | 1.54 GB | 1.75 GB | +13.6% |
| `qwen3.5:4b` | Q4_K_M | 2.55 GB | 1.07 GB | 3.62 GB | 3.38 GB | -6.6% |
| `qwen3.5:2b` | Q8_0 | 2.00 GB | 0.40 GB | 2.40 GB | 2.49 GB | +3.8% |

Three estimates are within 10%. The 2B Q4 result misses by more than 10%:
resident memory is 0.21 GB above the simple estimate. Treat this as a real
limitation of the estimate rather than attributing it to one cause without
additional measurements. The arithmetic omits engine allocations and other
runtime details; Qwen 3.5's hybrid attention also means a conventional
all-layers KV formula is not a literal description of its cache.

The 4B estimate is 0.24 GB above resident memory, also consistent with the
simple formula being approximate for a hybrid architecture. Resident memory
values come from Ollama's `/api/ps`, so comparisons should keep the runtime,
context, and measurement method fixed.
