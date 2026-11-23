# Lab 14 — Code guide
### What is provided, what is yours

| File | Status | What it is |
|---|---|---|
| `harness.py` | provided | your Module 1 Lab 1 harness on any model; en and hi-en separately |
| `speed.py` | provided | load, TTFT, prefill, decode, resident memory, T8's arithmetic |
| your Module 1 repo | **yours, unchanged** | `aip/`, `labs/lab1/`, `data/eval/`: the harness imports them as they are |

There is no code to write today. The work is choosing, running, reading and
deciding, which is most of what a model evaluation is.

---

## §1 · `harness.py`

Run with **your Module 1 environment**, from your Module 1 repo.

```
harness.py --model ollama/<tag> | lm_studio/<id> | <any litellm string>
           --profile gemini            instead of --model: a Module 1 profile
           --extractor labs.lab1.extract   (default: your Lab 1) | solutions.lab1_extract
           --split test | dev          --n N   first N tickets
           --no-think                  reasoning off, spelled right per runtime
           --ctx N                     Ollama context window (num_ctx)
           --workers 1                 1 = honest per-ticket latency
           --save path.json
```

What it does, in order:

1. imports your `aip` and registers one extra profile, `lab14`, that points
   every tier at the model under test (Module 1's `config.py` invites exactly
   this: "Add your own freely");
2. switches Module 1's response cache **off**: the cache is keyed on model,
   messages and temperature, not on `--no-think` or `--ctx`, so with it on, a
   `--no-think` run would silently replay a thinking run's answers;
3. wraps `litellm.completion` to add the options (`think`, `num_ctx`,
   `reasoning_effort` via `extra_body`); `aip.llm` imports it at call time, so
   every call gets them;
4. runs Module 1's `run_eval` with Module 1's metric on your extractor, and
   splits the results by the tickets' `language`.

Output: `all`, `en`, `hi-en`, each with `n`, `errors`, `needs_review`,
`field_accuracy`, `record_accuracy`, `schema_valid`; `per_field`; `p50_ms`,
`p95_ms`, `wall_s`; and the `options` used.

`needs_review` is not in Module 1's report, and the reason is in CONCEPTS
"Hidden reasoning": the extractor catches its own failures and files a blank
record, so `errors` stays 0.

## §2 · `speed.py`

Standard library only: runs natively or in the course container (it finds the
runtime at `localhost` or `host.docker.internal`, or `OLLAMA_HOST` /
`LMSTUDIO_HOST`).

```
speed.py <ollama tag>            --ctx 8192 --runs 5 --max-tokens 200
speed.py <lm studio id> --lmstudio
```

One warm-up run (it reports `load_s_first` and `cold_wall_s`), then `--runs`
measured runs, each with a unique first line so the runtime cannot reuse a
cached prompt. Medians are reported. For Ollama it adds `resident_gb` from
`/api/ps` and `estimate` from the model's own metadata (`/api/show`):
parameters, quantisation, layers, KV heads, head size. For a quantisation it
has no table entry for (e.g. `nvfp4`), the estimate says so rather than guess.

LM Studio's endpoint reports no memory. Read it from the app, or `lms ps`.
