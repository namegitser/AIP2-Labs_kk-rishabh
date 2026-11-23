# Lab 14 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

**Where commands run is different today.** The models run natively on your
laptop (Ollama, LM Studio: a model in Docker on a Mac cannot use the GPU). The
harness runs in **your Module 1 repo's environment**, exactly as in Module 1.
`speed.py` uses only the standard library and runs anywhere: in the course
container, or natively. Each block below says where. Coding agents allowed:
the skeptic keeps `reports/lab14/agent_log.md`.

---

## The lab in one line

> Keep the harness, change the model, and write down honestly what a laptop can
> do.

---

## Before you sit down

- [ ] `START_HERE_LAB14.md` done: Ollama installed and running, models pulled
      **for your RAM**, your Module 1 repo's environment works
- [ ] Each laptop's specs in `reports/lab14/machine.txt`: CPU, RAM, GPU, OS
- [ ] OVERVIEW read; T8 §3–§6 skimmed
- [ ] Heavy apps closed. Laptops plugged in (battery saver throttles the GPU)

> ⚠️ **The one that will bite you.** Two measurements on one laptop at once
> measure each other. If a harness run is going, that laptop does nothing else.

---

# 0 · Setup — 15 min

**0.1 — Where things are.** Set two variables **on your laptop**, in the terminal
you will use for the harness:

```bash
export M1=~/path/to/your-module1-repo          # has aip/, labs/lab1/, data/eval/
export AIP2=~/path/to/your-aip2-team-repo      # this repo
cd $M1 && mkdir -p $AIP2/reports/lab14
```

**0.2 — Ollama answers, and what is loaded:**

```bash
ollama list
ollama ps                     # the CONTEXT column: what your runtime loads by default
```

**0.3 — The harness finds your Module 1 code** (one ticket, fast model):

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --model ollama/granite4 --n 1
```

(Windows: `.venv\Scripts\python`. If your own `labs/lab1/extract.py` is
unfinished, add `--extractor solutions.lab1_extract`.)

> **Checkpoint.** `1 tickets (0 Hinglish) -> ollama/granite4` and a JSON block.

---

# 1 · Part A — speed and memory — 35 min

**1.1 — `A1`.** For each of your three models, **one at a time**:

```bash
python3 $AIP2/labs/lab14/speed.py granite4 --ctx 8192 --runs 5 | tee $AIP2/reports/lab14/speed_granite4.json
ollama stop granite4          # free the memory before the next one
```

> **Checkpoint.** Reference, M4 Max: granite4 decode **118 tok/s**, resident
> **2.91 GB**; qwen3.5:4b 46 tok/s, 3.41 GB; llama3.1:8b 37 tok/s, 5.92 GB.
> Without a GPU, expect several times slower decode. Your memory figures should
> be close to these, because memory depends on the model, not the machine.

**1.2 — `A2`.** In each JSON, compare `resident_gb` with `estimate`
(`weights_gb_est + kv_gb_est`). CONCEPTS "The arithmetic". A miss above 10%
needs a reason: a hybrid architecture? an engine that pre-allocates? a
quantisation with no table entry?

**1.3 — `A3`. Context.** One model at two contexts:

```bash
ollama stop qwen3.5:4b; python3 $AIP2/labs/lab14/speed.py qwen3.5:4b --ctx 4096  --runs 2 | grep resident
ollama stop qwen3.5:4b; python3 $AIP2/labs/lab14/speed.py qwen3.5:4b --ctx 32768 --runs 2 | grep resident
```

Write `context_study.md`: resident at each, the difference per 1,000 tokens of
context, and what your runtime loads when you do not say (0.2).

> **Done when:** three speed files, the arithmetic table, the context study.

---

# 2 · Part B — quality — 60 min

**2.1 — `B1`. The API baseline** (skip if your team has no Gemini key; use the
README's reference row and label it):

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --profile gemini --workers 4 \
    --save $AIP2/reports/lab14/quality_api.json
```

> **Checkpoint.** Reference: field **0.930** (Module 1's published number,
> reproduced), hi-en **0.904**. If yours is far off, your extractor differs from
> Module 1's reference. That is fine; it is your baseline, so every local model
> is compared with *it*.

**2.2 — `B2`. Each local model.** Thinking models (qwen3.5, gemma4, anything
whose `ollama show` lists `thinking`) get `--no-think`:

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --model ollama/qwen3.5:4b --no-think --ctx 8192 \
    --save $AIP2/reports/lab14/quality_qwen3.5-4b.json
```

A laptop without a GPU: add `--n 40` (the first 40 tickets; say so in the
report). Watch `needs_review` in the output: it counts the tickets where the
extractor gave up and filed a blank record.

> **Checkpoint.** Reference, 120 tickets: gemma4:e4b-mlx **0.923** field in 87 s;
> qwen3.5:4b 0.894; llama3.1:8b 0.845; granite4 0.805. On Windows and Linux
> use `gemma4:e4b` (the MLX build is Mac-only); expect it closer to 0.90.

**2.3 — `B3`. See the failure.** The same thinking model, reasoning left on, 10
tickets:

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --model ollama/qwen3.5:4b --n 10 \
    --save $AIP2/reports/lab14/thinking_failure.json
```

Look at `errors`, `schema_valid`, `needs_review` and `field_accuracy`. Then open
the newest trace in `$M1/.aip_traces/` and find what the model returned. Write
three sentences: what happened, what the harness said, and which number gave
it away.

> The reference: 120 tickets, 1 h 46 min, every record blank, `errors 0`,
> `schema_valid 1.000`. Ten tickets is plenty.

**2.4 — `B4`.** Per-field accuracy, your best local model against the API, from
the two JSON files. Where is the gap?

> **Done when:** a quality file per model, the failure seen and explained, the per-field gap.

---

# 3 · Part C — quantisation — 30 min

**3.1 — `C1`.** The same model at two bit-widths (pull the second at home, see
START_HERE). Quality with `harness.py`, speed and memory with `speed.py`, for
each.

> **Checkpoint.** Reference, qwen3.5:4b, Q4_K_M → Q8_0: field 0.894 → 0.907,
> record 0.458 → 0.492; decode 46 → 30 tok/s; resident 3.41 → 5.25 GB.

**3.2 — `C2`.** Is +1.3 points real? The test split has 120 tickets. CONCEPTS
"Is it bigger than the noise?" gives a quick way to check. Hinglish has 17: say
what you can and cannot conclude from them.

---

# 4 · Part D — portability and the recommendation — 25 min

**4.1 — `D1`.** A second runtime. LM Studio: load the model, start the server
(Developer tab, or `lms server start`), then:

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --model lm_studio/<model-id> --no-think --n 40 \
    --save $AIP2/reports/lab14/quality_lmstudio.json
```

(`lms ps` shows the id. llama.cpp's `llama-server` works the same way with
`--model openai/<id>` and `OPENAI_API_BASE=http://localhost:8080/v1`.)

> **Checkpoint.** Reference, Gemma 4 E4B: LM Studio's build 0.895 field at
> **16 s** per ticket; Ollama's build 0.923 at 0.64 s. Same name, different
> artefact. If your LM Studio run takes minutes per ticket, reasoning is on:
> check that `--no-think` is there.

**4.2 — `D2`.** The recommendation, in the report: a model for a laptop like
yours and one for a server; the number that decided each; what would change
your mind.

---

# 5 · Show & tell — 15 min

Three teams, three minutes: the one table, the thinking failure in one sentence,
the recommendation.

---

## Deliverables checklist

- [ ] `reports/lab14/`: `machine.txt`, `speed_*.json` (three models + the
      quantisation pair), `quality_*.json` (API + each local + LM Studio),
      `thinking_failure.json`, `context_study.md`, `agent_log.md`, `report.md`,
      `CONTRIBUTIONS.md`
- [ ] Tagged `lab14` and pushed

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| `is not a Module 1 repo (no aip/config.py)` | Run from your Module 1 repo, or pass `--module1` |
| `ModuleNotFoundError: litellm` | You used the course container's Python or the system Python. Use your Module 1 `.venv` |
| Every ticket blank, `needs_review` = n, 0 errors | Reasoning on (add `--no-think`), or a parameter the runtime rejected: open the newest trace in `.aip_traces/` |
| `UnsupportedParamsError` in a trace | litellm refused an option for that provider; `harness.py` already sends LM Studio's through `extra_body`. Tell us which runtime |
| A run takes minutes per ticket | Reasoning on, or the model does not fit and is swapping: `ollama ps` (PROCESSOR column: `100% GPU` is what you want) |
| `speed.py`: prefill in the thousands of tok/s | You are reading an old version that reused Ollama's prompt cache; the provided one prevents it |
| `speed.py`: `Connection refused` | Ollama is not running, or (in the course container) `OLLAMA_HOST` is wrong: `make check` |
| LM Studio: model not found | Use the id `lms ps` prints, including its publisher prefix |
| The numbers vary run to run | Laptop on battery, other apps, thermal throttling. Plug in, close apps, run again, report the spread |

---

## The sentence to leave with

> **A local model is a measurement, not a download: of that model, that build,
> that runtime, on that machine.**
