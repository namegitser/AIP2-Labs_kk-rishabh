# Lab 14 — Go Local
**3 hours · Teams of three · Prepared by T8 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

A prospective client, an insurer that is not allowed to send customer data
abroad, asks whether Aurora's ticket extraction (your Module 1 extractor) could
run on its own machines.
It wants three numbers per option: how good, how fast, how much hardware.
And it serves many customers who write in Hinglish.

**Run open models on your own laptops, measure them with the harness you built
in Module 1, and tell the client what it would get, what it would lose, and
what it would need.**

---

## Targets

The last column is the reference: Apple M4 Max laptop, 36 GB, Ollama 0.34,
Module 1's reference extractor on the 120-ticket test split (103 English, 17
Hinglish), one ticket at a time.

| What | Target | Reference |
|---|---|---|
| API baseline | your Module 1 Gemini numbers on the test split, en and hi-en separately | field **0.930**, record 0.625; hi-en field 0.904, record **0.471** |
| Three local models | sized to your RAM (START_HERE); at least one below 4B parameters | 7 measured, 3.4B–14.8B |
| Speed sheet | load, TTFT, prefill, decode, resident memory, per model; 5 runs | decode **13–187 tok/s**; resident 2.9–10.4 GB at 8K context |
| Arithmetic check | T8's estimate vs resident memory, per model; the misses explained | within 2% for llama3.1 / qwen2.5; overestimates hybrid qwen3.5 |
| Context study | one model's resident memory at two contexts | qwen3.5:4b **3.18 GB at 4K, 8.54 GB at 131K** |
| Quality sheet | field, record, schema validity, `needs_review`, en and hi-en, per model | best local: gemma4 e4b **0.923** field, **0.64 s** p50; 14B: 0.892 |
| The thinking failure | a thinking model run once without `--no-think` on ≥ 10 tickets; what the harness reported | qwen3.5:4b: every record blank, **0 errors, schema valid 1.000** |
| Quantisation | the same model at two bit-widths: quality, speed, memory | qwen3.5:4b Q4→Q8: field 0.894→**0.907**, decode 46→30 tok/s, 3.4→5.3 GB |
| Portability | the same harness through a second runtime's OpenAI endpoint | LM Studio Gemma 4 E4B: 0.895 field, **16 s** p50 (Ollama build: 0.923, 0.64 s) |
| Recommendation | one model for a laptop, one for a server, with the number that decided each | — |

**Your laptop is not the reference.** On a machine without a GPU, expect decode
speeds several times lower and use `--n 40` for the quality runs. Report the
machine (CPU, RAM, GPU if any, OS) at the top of every table.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup | Ollama up, models present, Module 1 environment works, API baseline file ready |
| 0:15–0:50 | **A** | Speed and memory: three models; the arithmetic; the context study |
| 0:50–1:50 | **B** | Quality: the harness on each model; the thinking failure |
| 1:50–2:20 | **C** | Quantisation: one model, two bit-widths |
| 2:20–2:45 | **D** | Portability, and the recommendation |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

Split the work: the harness runs are long and can run on one laptop while
another does the speed sheet on a different model. **Never two measurements on
one laptop at once.**

---

## Part A — Speed and memory (35 min)

**A1.** `speed.py` on each of your three models at `--ctx 8192`: load, TTFT,
prefill, decode, resident memory.

**A2.** T8's arithmetic against resident memory. Where it misses by more than
10%, say why.

**A3.** One model at two context sizes (e.g. 4096 and 32768). Resident memory at
each; the KV cache per 1,000 tokens.

---

## Part B — Quality (60 min)

**B1.** The API baseline: your own Module 1 run on the test split through
`harness.py --profile gemini`, or, without a working key, the reference row
above, labelled as such.

**B2.** `harness.py` on each local model, `--no-think` for thinking models.
Field, record, schema validity, `needs_review`; en and hi-en separately; p50.

**B3.** One thinking model **without** `--no-think`, `--n 10`. What did the
harness report, and how would you have noticed?

**B4.** Per-field accuracy for your best local model against the API. Where
does it lose?

---

## Part C — Quantisation (30 min)

**C1.** One model at two quantisations (the reference used `qwen3.5:4b` and
`qwen3.5:4b-q8_0`). Quality, decode speed, resident memory for each.

**C2.** Is the quality difference larger than the noise? Say how you decided.

---

## Part D — Portability and the recommendation (25 min)

**D1.** The same harness through a second runtime's OpenAI-compatible endpoint
(LM Studio, or `llama-server` from llama.cpp), `--n 40`. What changed besides
the model string?

**D2.** The recommendation: a model for a laptop like yours, and one for a
server, each with the measurement that decided it and the condition under which
you would change your mind.

---

## Deliverables

Committed and tagged **`lab14`**:

1. **Evidence** in `reports/lab14/`: `machine.txt` (your laptops' specs),
   `speed_*.json`, `quality_*.json` (from `harness.py --save`),
   `thinking_failure.json`, `context_study.md`, `agent_log.md`
2. **`reports/lab14/report.md`**, at most three pages:
   - the one table: API first, then each local model, on named machines
   - the arithmetic and the context study
   - where local loses (fields, Hinglish), and whether 4-bit matters here
   - the thinking failure, and what in your harness would catch it next time
   - the recommendation
   - one surprise, one negative result
3. **`reports/lab14/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| Speed and memory | 20% | Three models, five runs each; the arithmetic checked and misses explained; the context study |
| Quality | 30% | Harness unchanged; en and hi-en separate; `needs_review` reported; API baseline alongside |
| Quantisation | 15% | Same model, two bit-widths, three measures; noise addressed |
| Portability | 10% | A second runtime; what changed, measured |
| Recommendation and honesty | 25% | Named machines; a recommendation that follows from the numbers; the thinking failure seen and explained |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **The judgement fields.** Urgency and sentiment are where local models lose.
   Change Module 1's prompt (a copy, not the original) for your best local model
   and measure whether the gap closes, on dev, then once on test.
2. **Batching.** Run the harness with `--workers 4` on your fastest model. What
   happens to throughput, and to p95?
3. **An Indian-language model.** Find an open model trained for Indian
   languages that fits your laptop, read its licence, and run the Hinglish
   tickets through it. Does it beat the general models there?
