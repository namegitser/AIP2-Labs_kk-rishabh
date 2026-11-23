# T8 — Sovereign AI
**AI in Practice 2 · Theory 8 · 90 minutes · Week 4**

> **Prepares you for:** Lab 14 (go local) and Lab 15 (the air-gapped stack)
> **Assumes:** Module 1 (you know your harness's numbers on the API) and Labs
> 8–13. Today's question is whether the system can run with nothing leaving
> the building, and what that costs, measured.

---

## Running order

| Min | Segment |
|---|---|
| 0–12 | §1 Why it matters here |
| 12–22 | §2 The open-weights landscape, and licences |
| 22–37 | §3 Quantisation, measured |
| 37–52 | §4 Hardware arithmetic, and why context is memory |
| 52–62 | §5 Serving stacks and the OpenAI-compatible endpoint |
| 62–75 | §6 Hidden costs: invisible reasoning, "local" models that are not, libraries that phone home |
| 75–87 | §7 When local wins, when it loses |
| 87–90 | Labs 14–15 briefing |

Every number here was measured on this course's own tasks: Module 1's Lab 1
extraction harness and Lab 4 RAG evaluation, unchanged, on an Apple M4 Max
laptop (36 GB) with Ollama 0.34 and LM Studio, against Module 1's Gemini
baseline.

---

## 1. Why it matters here

Most of the Immersion partners you meet in January will not let customer data
reach a foreign API, and the reasons are specific:

- **The Digital Personal Data Protection Act, 2023** governs personal data of
  people in India. Its Rules were notified in November 2025, with most
  obligations phased in over the following eighteen months. Cross-border
  transfer is allowed except to countries the government restricts, **and
  stricter sectoral rules prevail**. Penalties run to ₹250 crore for failing to
  take reasonable security safeguards.
- **Sector regulators add their own rules.** The RBI has required payment-system
  data to be stored only in India since 2018. IRDAI's 2023 information and
  cyber-security guidelines set requirements for insurers, including on logs and
  where data is kept. Read the current text for the partner's sector; do not
  work from a summary, including this one.
- **NDAs** often forbid sending client material to any third party, whatever
  the law allows.

So the partner's question is not "which API is best" but **"what can we run
ourselves, and what does it cost us?"**. Engineering can answer it with numbers.
The rest of this lecture shows how.

---

## 2. The open-weights landscape, and licences

"Open" covers several different things: the weights you can download, the code
you can run, the data it was trained on (almost never), and what the licence
lets you do. Read the licence that ships **with** the model:
`ollama show <model> --license`. Measured on the models used this week:

| Model | Licence |
|---|---|
| IBM Granite 4, Qwen 3.5, Gemma 4, Qwen 2.5 | **Apache 2.0**: use, modify, redistribute, commercially |
| Llama 3.1 | **Llama 3.1 Community Licence**: above **700 million monthly active users** you need Meta's permission; "Built with Llama" attribution; an acceptable-use policy incorporated by reference |

**Indian-language models** are a moving field: AI4Bharat's IndicTrans2 for
translation, Sarvam's models, and the government-backed BharatGen programme
among others. None is a default for everything. Check each one's licence and,
above all, measure it on the partner's own Hinglish or Indic text (Lab 14's
stretch 3). The general models' Hinglish numbers are in §7.

---

## 3. Quantisation, measured

Weights stored in fewer bits: 16 (bf16), 8 (Q8_0), about 4.85 (Q4_K_M,
including its block scales), 4 (NVFP4). The claim "4-bit costs almost nothing"
is true for some models on some tasks. Measure it.

Qwen 3.5 4B, same runtime, same harness, Module 1's 120-ticket test split:

| | Q4_K_M | Q8_0 |
|---|---|---|
| field accuracy | 0.894 | 0.907 |
| record accuracy | 0.458 | 0.492 |
| decode speed | 46 tok/s | 30 tok/s |
| resident memory | 3.41 GB | 5.25 GB |

About a point of field accuracy, for 54% more memory and a third less speed.
And a caution about noise: record accuracy near 0.46 on 120 tickets has a
standard error of about 0.045, so a 3-point record difference is not
established by one run. On the 17 Hinglish tickets, almost nothing is.

---

## 4. Hardware arithmetic, and why context is memory

    memory ≈ weights + KV cache
    weights  ≈ parameters × bits-per-weight / 8
    KV cache ≈ 2 × layers × kv_heads × head_dim × context × 2 bytes

Checked against the runtime's own report, at an 8K context:

| Model | estimate | resident |
|---|---|---|
| Llama 3.1 8B, Q4_K_M | 4.87 + 1.07 = 5.94 GB | **5.92 GB** |
| Qwen 2.5 14B, Q4_K_M | 8.95 + 1.61 = 10.56 GB | **10.38 GB** |
| Qwen 3.5 9B, Q4_K_M | 5.85 + 1.07 = 6.92 GB | **5.77 GB** |

Within 2% for classic transformers. It **overestimates** Qwen 3.5, a hybrid
architecture where only some layers keep a KV cache: a formula is a model of
the machine, so check it against the machine.

**Context is memory.** The KV cache is sized by the context the runtime
*reserves*, not the prompt you send. Qwen 3.5 4B: **3.18 GB at 4K, 4.35 GB at
32K, 8.54 GB at 131K**. The reference laptop's Ollama had been set to a 131K
default, so a "3.4 GB model" took 8.5 GB. On an 8 GB laptop that decides
whether it runs at all.

**Speed is not size.** Decode on the reference laptop ranged from 13 tok/s
(Qwen 2.5 14B) to **187 tok/s** (Gemma 4 E4B, NVFP4, on Ollama's MLX engine).
The 8-billion-parameter Gemma decoded faster than the 3.4-billion Granite (118).

---

## 5. Serving stacks and the OpenAI-compatible endpoint

| Stack | For | Notes |
|---|---|---|
| **Ollama** | a laptop, a small server | one binary, a model library, `:11434` |
| **LM Studio** | a laptop, with a GUI | model browser, `:1234` |
| **llama.cpp** (`llama-server`) | the engine under much of the above | maximum control, GGUF files |
| **vLLM** | a GPU server, many users | continuous batching, high throughput; needs a proper GPU |

All of them speak **the same HTTP shape as OpenAI's chat completions API**.
That is the portability layer: Module 1's harness moved between Ollama and LM
Studio with one string changed.

What it does not make portable, measured on "Gemma 4 E4B":

| | Ollama (NVFP4, MLX) | LM Studio (GGUF) |
|---|---|---|
| field / record | 0.923 / 0.567 | 0.895 / 0.450 |
| per ticket (p50) | **0.64 s** | **16 s** |
| decode | 187 tok/s | 37 tok/s |

Same name, different artefact. Always report weights, format, runtime and machine.

---

## 6. Hidden costs

### 6.1 Invisible reasoning

Reasoning models think before they answer, and runtimes often return only the
answer. You still wait for every hidden token, and on an API you pay for it.
Measured:

- A trivial request: **174** output tokens with reasoning, **6** without.
- Qwen 3.5 4B through Module 1's **unchanged** harness, reasoning left on (the
  runtime's default): 1 h 46 min for 120 tickets, and **every record blank**. The
  model used its 2,048-token budget thinking and returned empty text. The
  harness "repaired" each twice, then filed a blank record, and reported **0
  errors and 100% schema validity**. Only field accuracy (0.624, a blank
  record's score) gave it away.

Turning reasoning off is spelled per runtime: Ollama honours `think: false`;
LM Studio ignored that and honoured `reasoning_effort: "none"`. This is Module
1's lesson about Gemini's billed-but-invisible thinking tokens, on your own
laptop.

### 6.2 A "local" model that is not local

`ollama list` on the reference laptop included `minimax-m2:cloud`. Asking about
it returned *"minimax-m2 was retired at 2026-06-16"*: the answer came from a
remote service. A model name inside a local runtime can send every prompt off
the machine. The `:cloud` suffix is the only sign.

### 6.3 Libraries that phone home

Air-gapped, with an egress proxy that logs and refuses every outbound attempt,
the very first thing caught was **`import litellm` fetching its model price
list from `raw.githubusercontent.com`**. It falls back to a bundled copy, so
nothing breaks and nobody notices. `LITELLM_LOCAL_MODEL_COST_MAP=True` stopped
it: zero attempts. "Zero external calls" is a claim to prove with a log, not a
property you assume.

---

## 7. When local wins, when it loses

Two tasks, measured on the same laptop, graded the same way.

**Extraction** (Module 1 Lab 1, 120 tickets):

| | Gemini API | best local (Gemma 4 E4B, Ollama MLX) | smallest (Granite 4, 3.4B) |
|---|---|---|---|
| field / record | 0.930 / 0.625 | **0.923** / 0.567 | 0.805 / 0.183 |
| Hinglish field / record | 0.904 / 0.471 | 0.875 / **0.471** | 0.706 / 0.059 |
| per ticket | 1.3 s | **0.64 s** | 0.85 s |

**Question answering** (Module 1 Lab 4–5, 45 golden questions; the local stack
fully sealed):

| | API stack | sealed stack |
|---|---|---|
| correctness | 0.775 | 0.688 (multi-hop 0.650 → **0.300**) |
| faithfulness | 0.933 | **0.956** |
| answerable questions declined | 3 | **7** |
| per question (p50) | 4.2 s | 4.5 s |

Read together:

| | Local wins | Local loses |
|---|---|---|
| **Quality** | narrow, well-specified tasks: extraction within a point of the API | reasoning that combines facts: multi-hop RAG; the smaller the model, the worse Hinglish |
| **Cost** | high, steady volume: the API at $0.0095/question is $19/day for 2,000 questions | low or spiky volume: capital, power and a person to run it |
| **Latency** | a small model on good hardware answered **faster** than the API | on weak hardware, and under concurrency: 4 clients cut throughput 600 → 385/h |
| **Operations** | no vendor can retire your model (two `:cloud` models on the reference laptop already had been) | you own updates, capacity, monitoring and the proof of the air gap |

The partner's question gets a measured answer, not a slogan: *for ticket
extraction, local is ready; for multi-step questions it is cautious and less
complete; here is what it would take to close that gap.*

---

## 8. Labs 14–15 briefing

- **Lab 14 — Go local.** Three models on your laptop, sized to its memory; the
  speed sheet and the arithmetic; Module 1's harness, unchanged, on each; the
  thinking failure seen once; one quantisation pair; one second runtime; a
  recommendation.
- **Lab 15 — The air-gapped stack.** Aurora in `docker compose`, on a network
  with no way out except to the model runtime; the air gap proven four ways; the
  quality delta against the API stack on Module 1's golden set; a sizing sheet
  for 2,000 questions a day.

---

## Reading

- The Digital Personal Data Protection Act, 2023, and the DPDP Rules, 2025
  (MeitY). Read §16 on transfers and §8 on safeguards.
- Your partner's sector regulator on data location: RBI's 2018 payment-data
  storage directive; IRDAI's 2023 information and cyber-security guidelines.
- Dettmers et al. (2023), *QLoRA*: the part on 4-bit NormalFloat; and the
  llama.cpp documentation on k-quants. What the letters in Q4_K_M mean.
- Kwon et al. (2023), *Efficient Memory Management for LLM Serving with
  PagedAttention* (vLLM). Why the KV cache is the thing to manage.

## Check yourself

1. A partner says "we can use any API, as long as it is in India". What do you
   need to know before you agree, and who would you ask?
2. A model card says 8B parameters, Q4_K_M. Estimate its weights. What else
   decides whether it fits on a 16 GB laptop?
3. Your 3.4 GB model takes 8.5 GB. Name the likely cause and the fix.
4. 4-bit scores 0.894 and 8-bit 0.907 on 120 tickets. Is 8-bit better? What
   would convince you?
5. The same model name is 25× slower in one runtime than in another. List three
   things that could differ.
6. Your harness reports 0 errors and 100% schema validity, and the answers are
   all blank. How is that possible, and which number would you check first?
7. How would you prove to a client that your stack made no external calls?
