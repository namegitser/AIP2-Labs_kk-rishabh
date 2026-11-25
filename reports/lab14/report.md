# Lab 14 Report

## Machine and measured table

Measured on Intel Core i5-8265U (4 cores / 8 threads), 12 GB RAM, Intel UHD
Graphics 620, Microsoft Windows 10; Ollama 0.40.17; CPU-only inference. Quality
runs used the first 40 test tickets except the API baseline, which used all 120.
Hinglish rows are based on 4 tickets in local runs and 17 in the API run.

| Runtime / model | Context | Field (all / en / hi-en) | Record | Schema valid | Needs review | p50 | Decode | Resident |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| API `gemini-3.5-flash-lite` | default | **0.909 / 0.913 / 0.890** | 0.483 | 1.000 | 28 | 1.079 s | — | — |
| Ollama / `granite4` | 8192 | — | — | — | — | — | 7.17 tok/s | 2.94 GB |
| Ollama / `qwen3.5:2b-q4_K_M` | 8192 | **0.859 / 0.868 / 0.781** | 0.325 | 1.000 | 1 | 23.838 s | 10.83 tok/s | 1.75 GB |
| Ollama / `qwen3.5:2b` Q8 | 8192 | **0.859 / 0.854 / 0.906** | 0.375 | 1.000 | 1 | 38.609 s | 6.81 tok/s | 2.49 GB |
| Ollama / `qwen3.5:4b` Q4 | 8192 | **0.866 / 0.875 / 0.781** | 0.425 | 1.000 | 20 | 50.843 s | 5.14 tok/s | 3.38 GB |

No quality file was produced for `granite4` on this machine. On KK's second
machine (i5-1240P, 7.6 GiB WSL2, CPU-only, `kk_results/`) granite4 scored
**0.775 / 0.788 / 0.656** field, 0.150 record, 4 needs_review on 40 tickets at
9.88 tok/s decode — the weakest local model measured. No LM Studio run was available on this machine.

## Arithmetic and context

At 8K context, measured resident memory was 2.94 GB for granite4 (estimate
2.73 GB), 1.75 GB for 2B Q4 (estimate 1.54 GB), 2.49 GB for 2B Q8 (estimate
2.40 GB), and 3.38 GB for 4B Q4 (estimate 3.62 GB). Granite misses the estimate
by 7.7%; 2B Q4 by 13.6%; 2B Q8 by 3.8%; and 4B Q4 by 6.6%. The 2B Q4 miss is
above 10%, but exact effective block-scale metadata is not exposed, so a
slightly incomplete memory model is the likely explanation.

For `qwen3.5:4b`, resident memory was 3.15 GB at 4096, 3.38 GB at 8192, and
4.23 GB at 32768. From 4096 to 32768, memory grew by about 1.08 GB, or
37.78 MB per 1000 context tokens. Ollama's default in this environment was
4096; the 8192 production setting adds only about 0.23 GB on this machine.

## Quality and quantisation

The API led overall field accuracy by 4.3 points over 4B Q4. Its weak fields
were urgency (0.617) and sentiment (0.858). On the local 40-ticket subset,
4B Q4 also scored 0.550 on urgency and 0.750 on sentiment. It was worst in
category (0.800) and failed at least 20 tickets through `needs_review`.

The 2B Q4 and Q8 runs tied on 40-ticket field accuracy (0.859). Q8 improved
record accuracy from 0.325 to 0.375 but was 0.74 GB larger and 62% slower.
With n=40 and the four Hinglish cases, this is not enough to establish a robust
quality difference. A 3-point record difference on 120 tickets or a 5-point
subset difference would both be within substantial sampling noise.

The 17-ticket Hinglish API result is not directly comparable to only 4 local
tickets. The 2B Q8 sample happened to score 0.906 while 2B Q4 scored 0.781,
but the small subset makes this reversal unsuitable for ranking.

## Thinking failure

With `--no-think` omitted, `qwen3.5:4b` on 10 tickets reported no errors,
`schema_valid=1.000`, and `needs_review=10`, while field accuracy fell to
0.838 and all records were effectively unresolved. The harness would expose
this next time by flagging a high `needs_review` rate plus a sudden
field/record accuracy collapse; `errors=0` or schema validity alone is not
sufficient. Reasoning should therefore remain disabled for unattended extraction.

## Portability

LM Studio was not installed or running, so no second-runtime harness result
could be measured without inventing evidence. This remains a required negative
result, not a passing portability measurement.

## Recommendation

- **12 GB laptop:** deploy Ollama `qwen3.5:2b-q4_K_M` first. It uses 1.75 GB,
  reaches 10.83 decode tok/s, and scores 0.859 field accuracy on the 40-ticket
  subset. Change to Q8 if record completeness is worth 0.74 GB and a roughly
  62% decode slowdown.
- **Server:** use the API baseline when data policy permits: it scored 0.909
  field accuracy on 120 tickets and avoided local `needs_review` failures.
  Where sovereignty requires a local deployment, 4B Q4 is preferable to the 2B
  models only if 0.866 field accuracy and 0.425 record accuracy justify its
  3.38 GB memory and 50.843 s p50. Re-evaluate if a GPU or full 120-ticket
  Hinglish measurement changes throughput or quality.

**Surprise:** Q4 and Q8 had the same 0.859 field accuracy on the 2B sample,
despite Q4 being faster and smaller. **Negative result:** the quality harness
cannot rank Hinglish meaningfully here because the local samples contain only
four Hinglish tickets.
