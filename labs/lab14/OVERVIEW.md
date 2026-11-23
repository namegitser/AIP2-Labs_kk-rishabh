# Lab 14 — Go Local
### Note for students · read before the lab

> **In one line.** You run open models on your own laptop, point your Module 1
> harness at them without changing a line of it, and produce the table a
> client will ask for: quality, speed and memory, English and Hinglish
> separately, against the API you used all of Module 1.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

Arc A ended with a verdict. At ₹500 a review, the honest claims model costs
more than it saves, so Aurora took your Lab 13 advice: every claim is now
reviewed, and the model only puts the review queue in order. The AI Aurora
sells is the other half of its platform, the one you built in Module 1: ticket
extraction and the policy assistant. And the next customer for those has a
condition.

Most of the Immersion partners you meet in January will not let their
customers' data reach a foreign API: the Digital Personal Data Protection Act,
a sector regulator, or simply an NDA. For them the question is not "which API
is best" but **"what can we run ourselves, and what does it cost us in
quality?"** That has to be answered with numbers, on their hardware, on their
task.

Your Module 1 harness already answers "how good is it" for one task, and you
know its numbers by heart. Today you keep the harness and change the model. By
the end you know what a laptop can do, which surprises most people in both
directions.

**What the reference found, so you know the shape of it:** the best local model
came within a point of the API on field accuracy, and answered twice as fast.
A 14-billion-parameter model scored *below* a 4-billion one. One model
returned a blank for every ticket for nearly two hours while the harness
reported no errors. Find out which happens on your laptop.

**Where it sits.** Lab 15 takes the whole Aurora service local, with the
network proven shut. Lab 18 runs an agent on the model you choose today.

---

## What you will build

- **Three local models** on your laptop, sized to its memory, and one of them in
  two quantisations
- **The speed sheet**: load time, time to first token, prefill and decode
  tokens per second, resident memory, and T8's arithmetic checked against it
- **The quality sheet**: Module 1's Lab 1 harness, unchanged, on each model;
  English and Hinglish tickets scored separately; against the API baseline
- **One portability run**: the same harness through a second runtime's
  OpenAI-compatible endpoint
- **A recommendation**: which model you would deploy for Aurora's tickets on a
  laptop, and on a server, and why

---

## How to approach it

**Size the models to your laptop before the lab.** A model that does not fit in
memory does not fail cleanly: it swaps, and your numbers become about your SSD.
The START_HERE page has a table by RAM.

**Measure one thing at a time.** Close other heavy apps. Do not run the speed
probe while a harness run is going. Two measurements sharing a GPU measure
each other.

**Look at more than the headline.** Field accuracy alone hid a model that
answered nothing. Check `needs_review`, the per-field scores, and the Hinglish
split before you believe any single number.

**Your numbers will not match the reference, and that is the point.** The
reference is a high-end Mac. The deliverable is *your* laptop's table, honestly
measured, and what it means for a client with the same machine.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T8 §1**: why local | Law, regulators and NDAs keep data in the building | the whole lab |
| **T8 §2**: the landscape and licences | Open weights are not all open the same way | Setup: read the licence of what you pull |
| **T8 §3**: quantisation | What 4-bit costs is measured, not asserted | Part C |
| **T8 §4**: hardware arithmetic | Memory ≈ weights + KV cache, and context decides the second | Part A |
| **T8 §5**: serving stacks | The OpenAI-compatible endpoint is the portability layer | Part D |
| **T8 §6**: hidden costs | Invisible reasoning; "local" models that are not | Part B |

---

## Hints

- **A thinking model through an unchanged harness can return nothing.** The
  reference spent 1 h 46 min producing 120 blank records with "0 errors". Run
  thinking models with `--no-think`, and run them *once* without it on a few
  tickets, so you have seen the failure yourself.
- **"Default" context is a setting, not a law.** On the reference Mac, Ollama
  was configured for 131,072 tokens, and a 3.4 GB model took 8.5 GB. Check
  yours (`ollama ps`, CONTEXT column).
- **The same name is not the same model.** Gemma 4 E4B was 0.64 s per ticket on
  one runtime and 16 s on another, with different accuracy. Report the
  runtime, the tag and the quantisation, always.
- **Seventeen Hinglish tickets is a small sample.** A 2-point difference there
  is noise. Say so rather than rank models on it.
- **Bigger is not always better, or slower.** Measure before you assume.

---

## What separates a good report from an adequate one

- An adequate report has a table. A good one has **one table** a client could
  read: quality, speed, memory, per model, **on a named machine**, with the API
  as the first row.
- An adequate report gives field accuracy. A good one shows where the local
  models lose (which fields) and **whether Hinglish loses more**.
- An adequate report says 4-bit is "slightly worse". A good one says by how
  much, on what, and **whether the difference is bigger than the noise**.
- A good report ends with a deployment recommendation that would change if the
  laptop changed, and says how.

---

## Questions we will discuss

1. Your best local model is within a point of the API on field accuracy and
   well behind on record accuracy. Which number should a client care about,
   and why?
2. The largest model you ran was not the best. What would make you choose it
   anyway?
3. A partner's laptops are 8 GB machines with no GPU. What would you ship them,
   and what would you tell them it costs?
4. Someone suggests an Ollama `:cloud` model because it is faster. What
   question do you ask before you say yes?
