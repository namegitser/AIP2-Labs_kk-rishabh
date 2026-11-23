# Lab 15 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container**, in `/workspace`, unless it
says *on your laptop*. The model runtime (Ollama) runs natively on your laptop.
Coding agents allowed: the skeptic keeps `reports/lab15/agent_log.md`.

```bash
dc() { docker compose -f labs/lab15/compose.airgap.yaml "$@"; }    # type this once per terminal
mkdir -p reports/lab15
```

---

## The lab in one line

> Seal it, try to break the seal, and only then measure what sealing cost.

---

## Before you sit down

- [ ] `START_HERE_LAB15.md` done: images built **at home** (the build needs the
      internet; the lab does not), models pulled, `GEMINI_API_KEY` in `.env`
- [ ] Lab 14's recommendation chosen as `AIRGAP_MAIN` (START_HERE §3)
- [ ] OVERVIEW read; T8 §5–§7 skimmed
- [ ] Laptop plugged in; heavy apps closed

> ⚠️ **The one that will bite you.** The seal around the containers is not a seal
> around Ollama. It runs on your laptop, with your laptop's internet. Part B4 is
> about exactly that. Do not skip it because B1–B3 passed.

---

# 0 · Setup — 15 min

```bash
dc up -d
dc ps                                          # aurora (healthy), egress, gateway: all Up
curl -s http://host.docker.internal:18100/health ; echo
```

> **Checkpoint.** `{"status":"ok", ... "index_built":false, ...}`. `index_built`
> is false until the first question.

---

# 1 · Part A — the sealed stack — 35 min

**1.1 — `A1`.** Read `labs/lab15/compose.airgap.yaml` end to end. Draw it:
`reports/lab15/diagram.png`. Three containers, two networks, and every arrow
labelled with a port.

**1.2 — `A2`. The first question**, then a different second one:

```bash
time curl -s -m 600 http://host.docker.internal:18100/ask -H 'content-type: application/json' \
  -d '{"question":"How many days do I have to submit a reimbursement claim after discharge?"}'; echo
time curl -s -m 600 http://host.docker.internal:18100/ask -H 'content-type: application/json' \
  -d '{"question":"What is the room rent limit on the Silver plan?"}'; echo
```

> **Checkpoint.** Reference: first **13.6 s** ("30 days ... [1][2]", with the
> archived 15-day rule noted as superseded), `cost_usd: 0.0`. Why is the first
> slower? `curl .../health` again: `index_built`.

**1.3 — `A3`.** `dc ps`: which container publishes a port? Why can Aurora not
publish one? (CONCEPTS "One door, two rules".)

---

# 2 · Part B — prove the seal — 45 min

Write everything into `reports/lab15/seal_tests.md`: the command, the output,
the egress log line. **Each test must first be shown failing.**

**2.1 — `B1`. Network**, from inside Aurora:

```bash
docker exec aip2-airgap-aurora-1 python -c "
import socket, urllib.request
for label, f in [('dns', lambda: socket.create_connection(('generativelanguage.googleapis.com', 443), 3)),
                 ('raw ip', lambda: socket.create_connection(('8.8.8.8', 53), 3)),
                 ('proxied', lambda: urllib.request.urlopen('https://generativelanguage.googleapis.com', timeout=5))]:
    try: f(); print(label, 'CONNECTED -- the seal is broken')
    except Exception as e: print(label, type(e).__name__, str(e)[:70])"
docker exec aip2-airgap-egress-1 cat /traces/egress.jsonl
```

> **Checkpoint.** `gaierror` (no DNS), `Network is unreachable`, `403`, and one
> log line: `CONNECT generativelanguage.googleapis.com:443`.

**2.2 — `B2`. A library that phones home.** A throwaway container on the sealed
network, *without* the variable:

```bash
docker run --rm --network aip2-airgap_airgap -e LITELLM_LOCAL_MODEL_COST_MAP= \
  -e HTTPS_PROXY=http://egress:18888 -e HTTP_PROXY=http://egress:18888 \
  aip2-aurora:airgap python -c "import litellm; print('imported')"
docker exec aip2-airgap-egress-1 tail -1 /traces/egress.jsonl
```

> **Checkpoint.** `CONNECT raw.githubusercontent.com:443`. Run it again with the
> variable set to `True`: no new line.

**2.3 — `B3`. An API model.** Point Aurora's answering model at Gemini and ask:

```bash
AIRGAP_MAIN=gemini/gemini-3.5-flash-lite AIRGAP_SMALL=gemini/gemini-3.5-flash-lite dc up -d aurora
# wait for (healthy): dc ps
curl -s -m 300 http://host.docker.internal:18100/ask -H 'content-type: application/json' \
  -d '{"question":"What is the room rent limit on the Silver plan?"}'; echo
docker exec aip2-airgap-egress-1 tail -2 /traces/egress.jsonl
```

> **Checkpoint.** 503 `upstream model unavailable`, and **probably no new log
> line**. The reference had none: with no API key inside the container, the
> client failed before trying the network. That is not a proof of the seal.
> Make it try: `docker exec -e GEMINI_API_KEY=dummy aip2-airgap-aurora-1
> python -c "import litellm; litellm.completion(model='gemini/gemini-3.5-flash-lite',
> messages=[{'role':'user','content':'hi'}], num_retries=0)"` and read the log.
> Then `dc up -d aurora` to put the local models back.

**2.4 — `B4`. The runtime.** From inside the seal, through the allowed door, a
cloud model:

```bash
docker exec aip2-airgap-aurora-1 python -c "
import litellm
try: print(litellm.completion(model='ollama/<any :cloud model>', api_base='http://gateway:11434',
         messages=[{'role':'user','content':'Reply ok.'}], num_retries=0).choices[0].message.content)
except Exception as e: print(type(e).__name__, str(e)[:160])"
```

(`ollama list` shows any `:cloud` models you have. If you have none, pair with a
team that has, or use the instructor's demonstration. **Do not sign in to a
cloud service to run this test.**)

> **Checkpoint.** Reference: *"minimax-m2.5 was retired at 2026-07-31"*, an
> answer from Ollama's cloud, and **nothing in the egress log**: the request went
> through the one permitted door, and the runtime carried it out.

**Close it**, *on your laptop*: quit Ollama, then start it with cloud features
off. `ollama serve --help` names the switch: `OLLAMA_NO_CLOUD` ("Disable Ollama
cloud features"). From a terminal: `OLLAMA_NO_CLOUD=1 ollama serve`. If you use
the desktop app, Ollama's FAQ ("How do I configure Ollama server?") shows how to
give the app an environment variable on your OS. Run 2.4 again: it must now
fail **on your laptop**, without reaching anything. The reference did not apply
this switch (the build machine's Ollama is the instructor's own), so **your
result here is the first measurement of it**: report exactly what you saw. Put the output
beside the first in `seal_tests.md`.

> **Done when:** four tests, each failing first and then holding, and the log.

---

# 3 · Part C — the quality delta — 45 min

Start these now; each prints progress.

```bash
dc --profile eval run --rm eval-local         # INSIDE the gap: ~5 min on the reference
dc --profile eval run --rm eval-api           # outside, Module 1's gemini profile: ~4 min
dc --profile eval run --rm eval-judge         # outside, one judge for both: ~9 min
dc --profile eval run --rm eval-judge python evaluate.py report \
  --in /results/answers_api.json /results/answers_local.json | tee reports/lab15/report_table.txt
```

(No Gemini key? Run `eval-local` only, and grade with a local judge: stretch 2.
Say so in the report.)

> **Checkpoint.** Reference: API correctness **0.775**, refusal precision 0.625,
> which are Module 1's own Lab 5 numbers, reproduced. Sealed: **0.688**,
> faithfulness **0.956** (higher), refusal precision **0.417** (12 declines).

**3.1 — `C2`.** Copy the answers out and break them down:

```bash
for a in local api; do docker run --rm -v aip2-airgap_results:/r aip2-aurora:eval cat /r/answers_$a.json > reports/lab15/answers_$a.json; done
```

Correctness by `kind`, and which answerable questions each stack declined
(`refused` or `partial`). Reference: multi_hop **0.650 → 0.300**; single_hop
equal.

**3.2 — `C3`.** Per question: count where local scored higher, lower, equal.
The sign test (CONCEPTS). Reference: 1 / 8 / 31, p = 0.039.

**3.3 — `C4`.** Three things this evaluation cannot tell you. Start with: who
graded it, and where did the answers go to be graded?

---

# 4 · Part D — the sizing sheet — 25 min

**4.1 — `D1`.** Aurora keeps a cache of model calls in a volume, which survives
restarts. Measure without it, restarting between runs:

```bash
AIRGAP_CACHE=0 dc up -d --force-recreate aurora     # wait for (healthy); ask one warm-up question
python labs/lab15/load_ask.py --concurrency 1 | tee reports/lab15/load_1.json
AIRGAP_CACHE=0 dc up -d --force-recreate aurora     # again: clears the answer cache
python labs/lab15/load_ask.py --concurrency 4 | tee reports/lab15/load_4.json
```

> **Checkpoint.** Reference: **600/h** at 1 client, p50 5.6 s; **385/h** at 4,
> p50 32 s. If `load_ask.py` warns about answers under 0.3 s, a cache served
> them. The reference's first attempt reported 1.66 million questions an hour.

**4.2 — `D2`.** `sizing.md`: your peak-hour assumption for 2,000 questions a day;
machines needed at your measured rate, with headroom; how requests reach the
model (queued, or concurrent?); the API's cost for the same volume (Module 1
measured $0.0095 a question). CONCEPTS "Sizing".

---

# 5 · Show & tell — 15 min

Three teams, three minutes: the runtime leak and how you closed it, the quality
delta by kind, the sizing sheet's one line.

---

## Deliverables checklist

- [ ] `reports/lab15/`: `diagram.png`, `seal_tests.md`, `egress.jsonl`
      (`docker exec aip2-airgap-egress-1 cat /traces/egress.jsonl`),
      `answers_local.json`, `answers_api.json`, `report_table.txt`,
      `load_1.json`, `load_4.json`, `sizing.md`, `agent_log.md`, `report.md`,
      `CONTRIBUTIONS.md`
- [ ] Tagged `lab15` and pushed
- [ ] At the end: `dc down` (add `-v` to delete the volumes too)

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| `gateway` exits: `host not found in upstream` | The config must resolve at request time (`resolver 127.0.0.11` and a `$$` variable). Use the provided file |
| `"aurora" variable is not set` warning, gateway 502 | A single `$` in the inline nginx config: compose substituted it. Write `$$` |
| `aurora` never healthy | `dc logs aurora`. A `SyntaxError` in a file you edited? `from __future__` must stay the first statement |
| Every answer "upstream model unavailable" | The model named in `AIRGAP_MAIN` is not pulled, or Ollama is not running *on your laptop*: `ollama list` |
| Answers take minutes, or come back empty | A reasoning model (qwen3.5): Aurora's Module 1 code does not turn reasoning off. Lab 14's failure. Use a model from START_HERE §3 |
| `load_ask.py`: answers under 0.3 s | A cache served them: `AIRGAP_CACHE=0` and `--force-recreate` |
| `eval-api` / `eval-judge`: authentication errors | `GEMINI_API_KEY` missing from `.env` in this repo (then `make up` so the container sees it) |
| Linux: gateway cannot reach Ollama | Ollama listens on 127.0.0.1 only: start it with `OLLAMA_HOST=0.0.0.0` |

---

## The sentence to leave with

> **"Nothing leaves" is a claim you prove with a log, and it covers everything
> on the machine: the containers, the libraries, and the runtime.**
