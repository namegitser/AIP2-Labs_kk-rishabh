# Lab 9 — the code: what is written for you, and what is yours

**Lab 9 is built by hand.** No Claude Code, Codex, Copilot or ChatGPT for
code in this lab. Your time-to-green today is the baseline Lab 10 measures a
coding agent against. Documentation, search engines and each other are fine.

| File | Status | Part |
|---|---|---|
| `bundle.py` | **provided**, run through `dvc repro` | 0 |
| `app.py` | provided + **yours**: `Claim`, `Batch`, `/predict`, `/predict/batch`, `/ready` | A |
| `test_contract.py` | **provided, do not edit it to make it pass** | A, B, D |
| `Dockerfile.naive` | **provided**: a colleague's first attempt. Build it, measure it | B |
| `Dockerfile` | **yours, from scratch** | B |
| `Dockerfile.dockerignore` | **yours, from scratch** | B |
| `cold_start.py` | **provided** | B |
| `load.py` | **provided** | C |
| `dvc.yaml` (repo root) | **yours to extend**: two stages, given in the runsheet | 0 |

---

## 1 · `bundle.py` (provided)

Reads `artifacts/lab08/{model.joblib, metrics.json, operating_point.json}` and
`labs/lab08/params.yaml`, and writes `artifacts/bundle/`:

| File | Contains |
|---|---|
| `model.joblib` | a copy of your Lab 8 model |
| `metadata.json` | `model_version` (`claims-triage-` + the first 12 characters of the fingerprint), `features` in training order, `categorical`, `boolean`, `threshold` (your **cost-optimal** threshold from Lab 8), `prediction_fingerprint`, `holdout_auc`, `trained_with` |

**Why a bundle and not just `model.joblib`.** A bare model file says nothing
about which columns it expects, in what order, or what threshold turns a
probability into a decision. A service that re-derives those gets them wrong
quietly, and the threshold ends up as 0.5, which Lab 8 measured at 12.9× the
cost of having no model at all.

---

## 2 · `app.py`

```bash
# development server, inside the course container; open http://localhost:18000/docs on your laptop
MODEL_DIR=artifacts/bundle uvicorn app:app --app-dir labs/lab09 --host 0.0.0.0 --port 18000 --reload

# the contract, in-process (no server needed)
MODEL_DIR=artifacts/bundle pytest -q labs/lab09/test_contract.py
```

### Provided

| Piece | What it does |
|---|---|
| `load_bundle()` + `lifespan` | loads the bundle **once at startup** into `STATE`, and times it (`load_ms`) |
| `Decision` | the response model: `claim_id`, `p_reject`, `decision`, `threshold`, `model_version` |
| `to_frame(claims)` | validated `Claim` objects → the model's feature frame, in bundle order |
| `decide(claims)` | scores them and applies the bundle's threshold |
| `GET /health` | liveness: `{"status": "ok"}` whenever the process is up |
| `GET /metadata` | version, threshold, fingerprint, AUC, library version |

### Yours

**`Claim`: the contract.** It must accept exactly the fields in
`test_contract.py`'s `FIELDS` list: `claim_id` plus the 19 features your Lab 8
model uses. For each field, the tightest honest type:

| Kind of field | Type | Example |
|---|---|---|
| category | `Literal[...]` of the values that actually occur | `plan: Literal["bronze", "silver", "gold", "platinum"]` |
| flag | `bool` | `documents_complete: bool` |
| count | `int` with bounds | `Field(ge=0, le=...)` |
| amount, ratio | `float` with bounds | `Field(gt=0, le=...)` |
| identifier | `str` with a length limit | `Field(min_length=1, max_length=40)` |

Get the allowed categories **from the data, not from memory**:

```bash
python -c "import pandas as pd; df = pd.read_parquet('data/claims/claims.parquet'); \
[print(c, sorted(df[c].unique())) for c in ['plan','language','channel','diagnosis_group','admission_type','hospital_network','claim_route']]"
```

Then decide what happens to a field the model must not see, such as
`assessor_note_length`. Pydantic's default is to **ignore** unknown fields
silently. Look up `ConfigDict(extra=...)` and choose.

**`Batch`.** `{"claims": [...]}` with at least 1 and at most 500 claims.
Oversized batches must be a 422, not a slow request.

**`POST /predict` and `POST /predict/batch`.** One line each: `decide()` does
the work.

**`GET /ready`.** 200 with `status`, `model_version` and `load_ms` once the
model is in `STATE`; a **503** otherwise. `HTTPException` is imported for you.

> **What "done" looks like.** `pytest -q labs/lab09/test_contract.py` →
> `15 passed`.

> ⚠️ **Do not add `from __future__ import annotations`** to `app.py`. With it,
> Pydantic cannot resolve the `Literal` aliases when the module is loaded the
> way the test loads it, and you get `PydanticUserError: ... is not fully
> defined`. Found building the reference; CONCEPTS explains the mechanism.

---

## 3 · `test_contract.py` (provided)

Loads **your** `labs/lab09/app.py` in-process with FastAPI's `TestClient`, or,
if `BASE_URL` is set, sends real HTTP to a running server. Same 15 tests
either way:

| Test | Checks |
|---|---|
| `test_valid_claim_gets_a_decision` | 200; a decision; `threshold < 0.5` (your Lab 8 operating point, not a default); a `claims-triage-` version |
| `test_batch_matches_single` | 20 claims as one batch = 20 single requests, to the last digit |
| `test_readiness` | `/health` 200, `/ready` says ready |
| `test_malformed_is_422_never_500` ×10 | missing field · unknown plan · unknown diagnosis · negative amount · string for a number · ratio out of range · **the leak column sent** · null · `{}` · a list instead of an object |
| `test_not_json_is_422` | a body that is not JSON |
| `test_batch_limit` | 501 claims |

---

## 4 · `Dockerfile.naive` (provided)

```dockerfile
FROM python:3.12
WORKDIR /app
COPY . .
RUN pip install fastapi uvicorn scikit-learn pandas joblib pyarrow
...
```

It works, and every line of it is a finding. Build it and measure it before
you write your own (RUNSHEET §2).

---

## 5 · `Dockerfile` + `Dockerfile.dockerignore` (yours)

Both live in `labs/lab09/`. Build from the **repo root**, so the context can
reach `pyproject.toml`, `uv.lock` and `artifacts/bundle/`:

```bash
docker build -f labs/lab09/Dockerfile -t claims:lab09 .
```

With BuildKit, a file named `<Dockerfile>.dockerignore` **next to the
Dockerfile** is used in place of a root `.dockerignore`, so each image in the
repo can have its own.

Your image must:

| Requirement | Why |
|---|---|
| install exactly what `uv.lock` pins, and only the serving dependencies | the pickle was made with scikit-learn 1.9.1; "latest" is a bet |
| use a **multi-stage** build: tools in the first stage, only the environment copied to the second | build tools are not runtime dependencies |
| start from `python:3.12-slim` | the full image carries a compiler toolchain you never run |
| run as a **non-root** user | a compromised process should not own the container |
| declare a **`HEALTHCHECK`** against `/ready` | so Docker (and later, an orchestrator) knows when it is actually serving |
| listen on `0.0.0.0:8000` inside | the laptop port is chosen at `docker run -p` time |
| send a **small build context**, via an allowlist ignore file | everything in the context can end up in the image |

`uv` is not in `python:3.12-slim`. Copy the binary in from its official image:
`COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv`, the same
version the course container uses. The flags that select only the serving
dependencies are in CONCEPTS, "The dependency groups".

The slim image has no `curl`. Write the health check with Python's
`urllib.request` instead.

---

## 6 · `cold_start.py` (provided)

```bash
python labs/lab09/cold_start.py --image claims:lab09 --runs 3 --wait-healthy
```

Starts a fresh container per run on `--port` (default 18001), times
`docker run` → first `200` from `/ready`, reports the model-load time the
service measured itself, optionally waits for Docker's health verdict, then
removes the container. **It refuses to start if something already answers on
that port**, and every wait has a deadline.

---

## 7 · `load.py` (provided)

```bash
python labs/lab09/load.py --concurrency 8                  # single claims, 15 s
python labs/lab09/load.py --batch 50 --concurrency 4       # 50 claims per request
python labs/lab09/load.py --url http://host.docker.internal:18002 ...   # another container
```

Closed loop: N workers each send a request, wait for the answer, and send the
next. It reports `claims_per_s`, `p50_ms`, `p95_ms`, `p99_ms`, `mean_ms` and
`errors`. The default URL is `http://host.docker.internal:18001`, your service
container as seen from inside the course container.
