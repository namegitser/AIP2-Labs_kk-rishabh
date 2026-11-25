# Part A3: Context and Memory

## Setup

Measured `qwen3.5:2b-q4_K_M` with Ollama 0.40.18 on WSL2, using its CPU
backend. The Lab 14 speed probe was run with two measured repetitions at each
context; each run used the same ticket prompt and a unique request prefix.
Resident memory is the value Ollama reported after the measured runs.

| Context | Resident memory | Weight estimate | KV estimate | Weight + KV estimate |
|---:|---:|---:|---:|---:|
| 4,096 | 1.63 GB | 1.14 GB | 0.20 GB | 1.34 GB |
| 32,768 | 2.11 GB | 1.14 GB | 1.61 GB | 2.75 GB |

The measured resident-memory increase was about 0.48 GB for 28,672 extra
context tokens. That is approximately **16.7 MB per 1,000 context tokens**.
This is calculated from resident values rounded to two decimal places, so it
should be treated as approximate.

## Interpretation

The arithmetic estimate grows by 1.41 GB between these settings, while Ollama's
measured resident value grows by only 0.48 GB. The estimate is a useful
first-order bound, not a substitute for measuring the exact architecture and
runtime. Qwen 3.5 uses a hybrid attention architecture; the simple
all-layers KV-cache formula does not describe its actual cache allocation.
Allocator and runtime overhead also affect resident memory.

The 8K speed run reported 1.75 GB resident. Taken together, these measurements
show that context size changes memory use, but not according to the simple
all-layers estimate for this model.

## Default context

The WSL Ollama server started with `OLLAMA_CONTEXT_LENGTH=0`; its startup log
reported a 4,096-token default for the CPU-only system. Explicit `--ctx` values
in the benchmark override that default. Always check `ollama ps` and state the
requested context when comparing memory.
