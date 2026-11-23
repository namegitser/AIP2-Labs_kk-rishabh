# Lab 14 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| A local model is four things | Setup | T8 §2, §5 |
| The five speed numbers | Part A | T8 §4 |
| The arithmetic | Part A | T8 §4 |
| Context is memory | Part A | T8 §4 |
| Quantisation | Part C | T8 §3 |
| Is it bigger than the noise? | Parts B, C | T8 §3 |
| Hidden reasoning | Part B | T8 §6 |
| The OpenAI-compatible endpoint | Part D | T8 §5 |
| Reading a licence | Setup | T8 §2 |

---

## A local model is four things

"Gemma 4 E4B" is not one thing you can measure. Four things decide the numbers:

| | Example | Measured effect |
|---|---|---|
| **Weights** | Gemma 4 E4B, Qwen 3.5 4B | the model's ceiling |
| **Quantisation / format** | Q4_K_M, Q8_0, NVFP4, GGUF, MLX | memory, speed, a little quality |
| **Runtime and engine** | Ollama (llama.cpp or MLX), LM Studio, vLLM | speed, defaults (reasoning, context) |
| **Machine** | M4 Max 36 GB; a CPU-only 8 GB laptop | everything about speed |

Measured: "Gemma 4 E4B" on Ollama's MLX build answered in **0.64 s** at 0.923
field accuracy; LM Studio's GGUF build of the same name took **16 s** at 0.895.
Report all four, always.

---

## The five speed numbers

| Number | What it is | Governs |
|---|---|---|
| **load** | weights into memory, once | cold start after idle (runtimes unload models) |
| **TTFT** | time to first token: queueing + reading the prompt | how long the user stares at nothing |
| **prefill** | prompt tokens per second | long documents, RAG contexts |
| **decode** | output tokens per second: what "tok/s" usually means | how long the answer takes |
| **resident** | memory while loaded | whether it fits beside everything else |

Prefill is usually 5–20× faster than decode (it runs in parallel over the
prompt); decode is one token at a time and limited by memory bandwidth. A
ticket extraction reads ~800 tokens and writes ~100, so decode dominates.

**A measurement trap the reference fell into:** the first speed probe reported
prefill at 8,915 tok/s. Every run after the warm-up was reusing the runtime's
cached copy of the identical prompt. `speed.py` now puts a unique line first.

---

## The arithmetic

    weights  ≈ parameters × bits-per-weight / 8
    KV cache ≈ 2 × layers × kv_heads × head_dim × context × 2 bytes

Measured against resident memory at an 8K context:

| Model | weights + KV (estimate) | resident |
|---|---|---|
| llama3.1:8b Q4_K_M | 4.87 + 1.07 = 5.94 GB | **5.92 GB** |
| qwen2.5:14b Q4_K_M | 8.95 + 1.61 = 10.56 GB | **10.38 GB** |
| qwen3.5:9b Q4_K_M | 5.85 + 1.07 = 6.92 GB | **5.77 GB** |

For a classic transformer the arithmetic holds to within 2%. It **overestimates**
qwen3.5, a *hybrid* architecture in which only some layers keep a KV cache. The
formula is a model of the machine, and it needs checking against the machine.

---

## Context is memory

The KV cache grows with the context the runtime **reserves**, not the prompt
you send. Measured, qwen3.5:4b:

| Context | 4,096 | 32,768 | 131,072 |
|---|---|---|---|
| Resident | **3.18 GB** | 4.35 GB | **8.54 GB** |

On the reference Mac, Ollama had been configured with a 131,072-token default,
so the model "that needs 3.4 GB" took 8.5 GB. On an 8 GB laptop that is the
difference between running and swapping. Your runtime's default is a setting:
find it (`ollama ps`, the CONTEXT column) and choose it. How to set it, measured:
[`docs/toolkit/local-models-ollama.md`](../../docs/toolkit/local-models-ollama.md)
§4. In short: the Ollama desktop app sets the default from its own settings
(that is where the 131,072 came from), and the OpenAI-style `/v1` endpoint that
Labs 17–18 use ignores a per-request `num_ctx`, so set the server default or
use a Modelfile.

---

## Quantisation

Weights stored in fewer bits: 16 (bf16), 8 (Q8_0), about 4.85 (Q4_K_M, with its
block scales), 4 (NVFP4). Fewer bits give less memory, often more speed, and
some quality lost. **How much** depends on the model and the task, so measure it.

Measured, qwen3.5:4b, same runtime and harness:

| | Q4_K_M | Q8_0 |
|---|---|---|
| field / record | 0.894 / 0.458 | 0.907 / 0.492 |
| decode | 46 tok/s | 30 tok/s |
| resident | 3.41 GB | 5.25 GB |

8-bit bought about a point of field accuracy for 54% more memory and a third
less speed. Whether that is worth it is a decision, not a fact.

---

## Is it bigger than the noise?

A quick check for a proportion: the standard error is √(p(1 − p)/n).

- Record accuracy near 0.46 on 120 tickets: SE ≈ 0.045. A 3-point difference
  between two models is **inside** one SE: not established.
- On 17 Hinglish tickets: SE ≈ 0.12. Almost nothing on that subset is
  established by one run.

Better, because both models saw the same tickets: compare them **ticket by
ticket**. Count the tickets where A got more fields right and those where B
did, and ignore ties. If it is 14 to 9, that is a coin-flip-sized difference; if
it is 30 to 5, it is not (a sign test, T3's paired thinking). Say which you
used.

---

## Hidden reasoning

Reasoning ("thinking") models write a private chain of thought before the
answer. Runtimes often return only the answer, but you wait for, and on an API
pay for, every hidden token. Measured:

- A trivial request: **174** output tokens with reasoning, **6** without.
- qwen3.5:4b through the unchanged Module 1 harness, reasoning on: the model
  used the whole 2,048-token budget thinking and returned **empty content**.
  All 360 calls. The harness "repaired" twice, then filed a blank record.
  **Report: 0 errors, schema validity 1.000**, 1 h 46 min. Only field accuracy
  (0.624, exactly a blank record's score) showed it.

Turning it off is spelled differently per runtime (measured): Ollama honours
`think: false`; LM Studio ignores that and honours `reasoning_effort: "none"`.
`harness.py --no-think` sends the right one.

---

## The OpenAI-compatible endpoint

Ollama (`:11434/v1`), LM Studio (`:1234/v1`), llama.cpp's `llama-server`,
vLLM and most hosted APIs all speak the same HTTP shape as OpenAI's chat
completions. That is why your harness moved between them with **one string**
changed. It is the portability layer that makes "try it local, deploy it on a
server" a configuration change.

What it does not make portable: defaults (reasoning on or off, context size),
which options each server honours, and the numbers.

---

## Reading a licence

Open weights are not all open the same way. From the models themselves
(`ollama show <model> --license`):

| Model | Licence |
|---|---|
| granite4, qwen3.5, gemma4, qwen2.5 | Apache 2.0: use, modify, redistribute, commercially |
| llama3.1 | Llama 3.1 Community Licence: above 700 million monthly active users you need Meta's permission; "Built with Llama" attribution; an acceptable-use policy |

Read the licence of what you pull before a client builds on it.
