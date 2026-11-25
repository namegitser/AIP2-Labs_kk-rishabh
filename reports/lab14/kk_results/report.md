# Lab 14 — KK second-machine results

Machine: 12th Gen Intel Core i5-1240P (16 logical CPUs), 7.6 GiB visible to
WSL2, no GPU (Ollama CPU backend), Ollama 0.40.18. All local runs at
`num_ctx=8192`, `--no-think` unless stated. Evidence files are in this folder.

## Measured table

| Runtime / model | n | Field (all / en / hi-en) | Record | Schema | Needs review | Decode | TTFT | Resident |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| API `gemini-3.5-flash-lite` | 120 | 0.909 / 0.913 / 0.890 | 0.483 | 1.000 | 28 | — | — | — |
| Ollama `granite4` (Q4_K_M) | 40 | 0.775 / 0.788 / 0.656 | 0.150 | 1.000 | 4 | 9.88 tok/s | 4.43 s | 2.94 GB |
| Ollama `qwen3.5:2b-q4_K_M` | 10 | 0.812 / 0.806 / 0.875 | 0.100 | 1.000 | 0 | 13.34 tok/s | 2.57 s | 1.75 GB |
| Ollama `qwen3.5:2b` (Q8_0) | 10 | 0.762 / 0.792 / 0.500 | 0.100 | 1.000 | 6 | 10.78 tok/s | 3.92 s | 2.49 GB |
| Ollama `qwen3.5:4b` (Q4_K_M) | 10 | 0.850 / 0.833 / 1.000 | 0.200 | 1.000 | 1 | 7.18 tok/s | 8.67 s | 3.38 GB |

Speed: 5 measured runs per model. Hinglish (hi-en) is **4 tickets** for
granite4 and **1 ticket** for each Qwen run, so hi-en numbers are anecdotes,
not measurements of Hinglish quality.

## Arithmetic and context

See `arithmetic_check.md`: weights + all-layer KV estimate vs resident memory
was within 10% for granite4 (+7.7%), 2B Q8 (+3.8%) and 4B (−6.6%); 2B Q4 missed
by +13.6% (runtime overhead not in the estimate). See `context_study.md`:
2B Q4 resident went 1.63 GB (4K) → 2.11 GB (32K), ≈16.7 MB per 1K tokens,
far below the 1.41 GB the all-layer KV formula predicts — Qwen 3.5's hybrid
attention does not cache every layer. Ollama's default context here was 4,096.

## Quantisation (2B Q4 vs Q8)

Q4 was faster (13.34 vs 10.78 tok/s decode), smaller (1.75 vs 2.49 GB) and on
10 tickets scored 0.812 vs 0.762 field accuracy. A 5-point gap on 10 tickets ×
8 fields (80 field decisions) is ~4 fields — within sampling noise, so we do
not claim Q4 is more accurate; we claim it is **not measurably worse** and is
cheaper. The team's 40-ticket run (0.859 vs 0.859) agrees.

## Thinking failure

`qwen3.5:2b-q4_K_M` without `--no-think`, 1 ticket (as agreed, because of
cost): `errors=0`, `schema_valid=1.000`, but `needs_review=1`, field 0.75,
record 0.0, and **p50 = 711 s** for one ticket (vs ~9 s with thinking off).
Errors and schema validity hide the failure; latency and `needs_review` rate
expose it. One ticket is an illustration, not a rate.

## Portability

LM Studio (`llmster` 0.1.1-2) is installed on this machine, but no harness run
through its OpenAI endpoint was completed. Negative result: no Part D number.

## Recommendation (this machine)

`qwen3.5:2b-q4_K_M`: fastest decode (13.34 tok/s), smallest (1.75 GB, fits
easily in 7.6 GiB), no measurable quality loss vs Q8. Change to `qwen3.5:4b`
if a 40+ ticket run shows its field-accuracy lead (0.850 vs 0.812 here) holds,
since it costs ~2× the memory and ~1.9× slower decode. granite4 is the weakest
measured local model (0.775 field, 0.150 record on 40 tickets).
