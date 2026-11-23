# Lab 15 — Code guide
### What is provided, what is yours

| File | Status | What it is |
|---|---|---|
| `compose.airgap.yaml` | provided: **read every line** | the stack, the networks, the gateway's nginx, the eval services |
| `aurora/` | provided | Module 1's reference Aurora service, vendored (below) |
| `aurora/Dockerfile` | provided | the service image (`runtime`) and the evaluation image (`eval`) |
| `aurora/evaluate.py` | provided | Module 1's RAG evaluation, split: `answer`, `judge`, `report` |
| `egress_log.py` | provided | the egress logger: logs every outbound attempt, allows none |
| `load_ask.py` | provided | questions per hour through the gateway, with a cache alarm |
| your analysis and sizing | **yours** | by-kind breakdown, the paired test, the sizing sheet |

There is little code to write. The work is reading a system, attacking it, and
measuring it honestly.

---

## §1 · `aurora/`, Module 1 vendored

```
aurora/aip/                 Module 1's toolkit, unchanged except one profile in config.py
aurora/aurora_ref/search.py labs/lab3/search.py       (import paths only)
aurora/aurora_ref/rag.py    solutions/lab4_rag.py     (import paths only)
aurora/aurora_ref/service.py solutions/lab7_service.py (import paths only)
aurora/aurora_ref/m1_evaluate.py solutions/lab4_evaluate.py (import paths only)
aurora/data/corpus/         the 30 Aurora policy documents
aurora/data/eval/rag_golden.jsonl  the 45 golden questions (eval image only)
```

Every changed line is marked `# Lab 15`. The one functional addition, in
`aip/config.py`, is a profile read from the environment, so the models are
chosen in `compose.airgap.yaml`, not in code:

```python
PROFILES["env"] = {tier: os.getenv(f"AIP_MODEL_{tier}", "") for tier in ("SMALL", "MAIN", "LARGE", "EMBED")}
```

## §2 · `compose.airgap.yaml`

| Service | Networks | Does |
|---|---|---|
| `aurora` | `airgap` | the service; `AIP_MODEL_*` from `AIRGAP_*` variables; `OLLAMA_API_BASE=http://gateway:11434`; `HTTP(S)_PROXY=http://egress:18888`; `AIP_CACHE` from `AIRGAP_CACHE` |
| `egress` | `airgap` | `egress_log.py`, logging to `/traces/egress.jsonl` |
| `gateway` | `airgap`, `outside` | nginx: `:8000` → Aurora, `:11434` → `host.docker.internal:11434`; the only published port, 18100 |
| `eval-local` | `airgap` | `evaluate.py answer` with Aurora's models |
| `eval-api` | `outside` | `evaluate.py answer` on Module 1's `gemini` profile |
| `eval-judge` | `outside` | `evaluate.py judge` with `AIP_JUDGE` |

Three details that each cost the reference time:

- nginx resolves upstream names **at start-up** unless told otherwise, so the
  gateway uses `resolver 127.0.0.11` (Docker's DNS) and a variable.
- compose substitutes `$name` inside inline configs, so nginx variables are
  written `$$name`.
- the service image's `HEALTHCHECK` is inherited by every container started from
  it, so `egress` and the eval services disable it.

## §3 · `evaluate.py`

- `answer --tag T --out F`: builds the retriever, runs Module 1's
  `answer_question` on all 45 questions, and saves per question the answer, the
  `refused`, `partial`, `citations_valid` and `repaired` flags, the retrieved
  context and doc ids, and latency, plus the models and index build time.
- `judge --in F...`: Module 1's `judge_faithfulness` and `judge_correctness`,
  with `AIP_JUDGE` as every tier. It writes scores back into each file.
- `report --in F...`: Module 1's `run_full` metrics, side by side.

## §4 · `egress_log.py`

An asyncio server: reads the request line (`CONNECT host:443` or
`GET http://...`), logs it as a JSON line, answers `403`, closes. Standard
library only. Its docstring says what it cannot catch.

## §5 · `load_ask.py`

The 45 golden questions, each once, `--concurrency N` threads, through the
gateway. It warns on answers from Aurora's answer cache, and on any answer
faster than 0.3 s ("no model answers that fast"), because Module 1's call cache
survives restarts.
