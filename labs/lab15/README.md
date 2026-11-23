# Lab 15 — The Air-Gapped Stack
**3 hours · Teams of three · Prepared by T8 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

The insurer from Lab 14 liked your numbers and has one condition before it
talks further: **"Show us Aurora answering our staff's policy questions with
nothing leaving the machine. Prove it. Tell us what we lose, and what hardware
2,000 questions a day would need."**

---

## Targets

The last column is the reference, on the Lab 14 machine (M4 Max, 36 GB), with
Gemma 4 E4B (`gemma4:e4b-mlx`) and `nomic-embed-text` through Ollama.

| What | Target | Reference |
|---|---|---|
| The stack | `docker compose up`: Aurora, gateway, egress logger; Aurora answers through the gateway | image **652 MB**; first answer **13.6 s** (builds the index) |
| Seal, network | from inside Aurora: DNS fails, a raw IP is unreachable, a proxied request is refused and logged | `name resolution` / `Network is unreachable` / `403` + log line |
| Seal, libraries | the egress log with and without `LITELLM_LOCAL_MODEL_COST_MAP` | without: `CONNECT raw.githubusercontent.com:443`; with: nothing |
| Seal, an API model | Aurora pointed at an API model: fails, and the attempt is **in the log** | with no key: 503 but **no log line** (never tried); dummy key: logged, 403 |
| Seal, the runtime | a `:cloud` model through the gateway: what happens, and your fix | **left the machine** via Ollama ("retired at 2026-07-31"); fix: `OLLAMA_NO_CLOUD=1`, verified by you |
| Quality delta | Module 1's metrics, sealed vs API, same judge, 45 questions | correctness **0.775 → 0.688**; faithfulness 0.933 → 0.956; refusal precision 0.625 → **0.417**. A second run: 0.812 → 0.738, refusal precision 0.714 → 0.556. Expect a few points between runs; the gap is the result |
| Where it loses | correctness by question kind; a paired test | multi-hop **0.650 → 0.300**; single-hop equal; worse on 8, better on 1, sign test **p = 0.039** |
| Sizing | questions/hour at 1 and 4 clients, uncached; hardware for 2,000/day with a stated peak | **600/h** at 1 client, **385/h** at 4 (slower); API $19/day |

**Your model and laptop will differ.** On an 8 GB laptop use a smaller model
(START_HERE). The shape to expect: the seal holds at the container and leaks at
the runtime until you close it; local is close on simple questions and behind
on multi-step ones.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup | Images built (at home), models present, stack up |
| 0:15–0:50 | **A** | The sealed stack: read it, run it, the first question |
| 0:50–1:35 | **B** | Prove the seal: four tests, each made to fail first |
| 1:35–2:20 | **C** | The quality delta |
| 2:20–2:45 | **D** | The sizing sheet |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

Part C's two answer runs take 4–5 minutes each on the reference machine and
the judge about 9: start them, and work on Part B's write-up while they run.

---

## Part A — The sealed stack (35 min)

**A1.** Read `compose.airgap.yaml`. Draw it: which container can reach what, and
through which port.

**A2.** Bring it up and ask the first question through the gateway. Time it,
and say why the first question is slower than the second.

**A3.** From outside the stack: why can you not reach Aurora on any port except
the gateway's?

---

## Part B — Prove the seal (45 min)

**B1. Network.** From inside Aurora: DNS, a raw IP, and a proxied request.
Record each result and the egress log line.

**B2. Libraries.** Start a throwaway container *without*
`LITELLM_LOCAL_MODEL_COST_MAP`, import litellm, read the egress log. Then
explain why the variable is in the Dockerfile.

**B3. An API model.** Point Aurora at the Gemini API. Show the failure **and**
the log line. If there is no log line, find out why before you call it a
proof.

**B4. The runtime.** Use a `:cloud` model through the gateway. What reached the
internet, and how? Close it (`OLLAMA_NO_CLOUD`, CONCEPTS), and show the same
test failing locally.

---

## Part C — The quality delta (45 min)

**C1.** `eval-local` (inside the gap), `eval-api` (outside), `eval-judge`
(outside), `report`.

**C2.** Correctness by question kind, and which answerable questions each stack
declined.

**C3.** Is the difference real? A paired test, per question (CONCEPTS).

**C4.** What the evaluation cannot tell you, starting with the judge.

---

## Part D — The sizing sheet (25 min)

**D1.** `load_ask.py` at 1 and 4 clients, with Aurora's call cache off,
restarted between runs.

**D2.** Hardware for 2,000 questions a day: your peak-hour assumption, the
machines needed at your measured rate, and the API's cost for the same volume.

---

## Deliverables

Committed and tagged **`lab15`**:

1. **Code:** anything you changed in `labs/lab15/` (a model choice, a fix), with
   a comment saying why
2. **Evidence** in `reports/lab15/`: `diagram.png` (A1), `seal_tests.md` (B1–B4
   with outputs and log lines, each shown failing first), `egress.jsonl`,
   `answers_local.json`, `answers_api.json`, `report_table.txt`,
   `load_1.json`, `load_4.json`, `sizing.md`, `agent_log.md`
3. **`reports/lab15/report.md`**, at most three pages:
   - the stack, and what each door allows
   - the four proofs, and which one surprised you
   - the quality delta: every metric, by kind, the paired test, the declines
   - the sizing sheet with its assumptions
   - one surprise, one negative result
4. **`reports/lab15/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| The stack | 15% | Running; drawn; the doors explained |
| The proofs | 30% | Four tests, each shown failing then passing; the log as evidence; the runtime leak found and closed |
| The quality delta | 30% | Module 1's metrics both ways, one judge; by kind; a paired test; the limits of the evaluation stated |
| Sizing | 15% | Uncached measurements at two concurrencies; hardware from a stated peak; the API's cost alongside |
| Honesty | 10% | Every claim has a number; the agent log |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **Close the multi-hop gap.** Module 1's Lab 5 left an untested idea:
   decompose multi-part questions (`aip.rag.multi_query`). Try it on the local
   stack, and measure on multi-hop questions.
2. **A local judge.** Grade the sealed answers with a local model as judge too,
   and measure its agreement with the API judge (Module 1's `judge_agreement`).
   Could the whole evaluation stay inside the gap?
3. **Pull the cable.** Turn your laptop's Wi-Fi off, run `eval-local` and one
   `:cloud` request. What still works?
4. **Observability, sealed.** Add Lab 13's Prometheus to the `airgap` network.
   What does Aurora need to export to it?
