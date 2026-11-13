# SPEC — Policy History service



Source: `labs/lab10/BRIEF.md`. Every sentence of the brief lands below as a
testable rule, under "Decided not to do", or under "Open questions".

## Files
| Path | What |
|---|---|
| `labs/lab10/app.py` | the FastAPI service (implemented by the agent in Part C) |
| `labs/lab10/Dockerfile`, `labs/lab10/Dockerfile.dockerignore` | the service image; allowlist ignore file |
| `labs/lab10/tests/test_history.py` | our tests: this spec's contract |

## Configuration
- **Data directory** comes from the environment variable `DATA_DIR`, default
  `/data`. It must contain `policies.parquet` and `claims.parquet`. Locally:
  `DATA_DIR=data/claims`; in the container the directory is mounted at `/data`
  (read-only).
- **Loaded once, at startup** (FastAPI `lifespan`), never per request. At
  startup the service:
  - reads **only** these columns:
    - `policies.parquet`: `policy_id, plan, sum_insured, policy_start_date,
      eldest_age, declared_ped, language, city_tier`
    - `claims.parquet`: `claim_id, policy_id, claim_date, claim_amount,
      diagnosis_group`

    Forbidden columns (see "Never returned") are **never loaded into memory**.
  - builds an index from `policy_id` to that policy's claims, already sorted in
    filing order, so a request does no sorting or full-table scan.
- **If loading fails** (missing directory, missing file, missing column), the
  error is logged and the process **exits non-zero**. It must not swallow the
  error (no `try/except: print`), and must not start serving with empty data.
- `/ready` is 503 until loading has finished, 200 after.

## Constants
| Name | Value | Why |
|---|---|---|
| `HISTORY_START` | `2024-01-01` | the brief: the extract covers claims from 1 Jan 2024; before that the service has no history and must not imply "no claims" |
| `EXTRACT_DATE` | `2025-12-31` | the brief: the extract was taken on 31 Dec 2025; after that the service cannot know |

- Both are **constants in code** taken from the brief, not computed from the
  data (the latest claim in the data need not fall on the extract date).
- **Answerable dates:** `HISTORY_START ≤ as_of ≤ EXTRACT_DATE`, both ends
  included.
- **No `as_of` given** → `as_of = EXTRACT_DATE` ("the latest data you have" is
  the extract date, not today's date).

## Endpoints

### Common rules

**`policy_id`** (path parameter): must match `^AUR-[0-9]{7}$` exactly:
uppercase `AUR`, a hyphen, seven digits, nothing else (no whitespace, no
lowercase).

**`as_of`** (query parameter, optional, on `/claims` and `/summary` only):
- Format: `YYYY-MM-DD` only, a real calendar date (`2025-02-30` is malformed).
  No times, no time zones, no other formats.
- Out of range (before `HISTORY_START` or after `EXTRACT_DATE`) → refused.

**Status codes**

| Situation | Status | Body |
|---|---|---|
| success | 200 | as below |
| `policy_id` malformed | **422** | `{"detail": "..."}` naming the problem |
| `as_of` malformed | **422** | `{"detail": "..."}` |
| `as_of` before `HISTORY_START` or after `EXTRACT_DATE` | **422** | `{"detail": "..."}` stating the answerable range |
| `policy_id` well-formed but not in `policies.parquet` | **404** | `{"detail": "policy not found"}` |
| anything else unexpected | 500 must never happen for any client input | — |

**Order of checks** (the first failure wins):
1. `policy_id` format → 422
2. `as_of` format → 422
3. `as_of` range → 422
4. policy exists → 404

So a request that is both malformed **and** about an unknown policy gets
**422**: we never look up a request we have already found to be wrong.

**Error bodies** never contain data from the extract, file paths or stack
traces. Echoing the caller's own input is allowed.

**Dates** in responses: strings `YYYY-MM-DD`. **Amounts**: JSON numbers
(rupees, as stored). **Counts**: integers.

### `GET /health`
Liveness. `200 {"status": "ok"}` whenever the process is up, before or after
loading. No other checks.

### `GET /ready`
Readiness. `200 {"status": "ready", "policies": <int>, "claims": <int>}` once
the data is loaded (the counts of rows loaded); `503 {"detail": "not ready"}`
before that. The image's `HEALTHCHECK` calls this endpoint.

### `GET /policies/{policy_id}`
The policy itself. No `as_of` parameter: the policy master is a snapshot as of
the extract.

`200`:
```json
{
  "policy_id": "AUR-7000803",
  "plan": "silver",
  "sum_insured": 500000,
  "policy_start_date": "2022-07-09",
  "eldest_age": 61,
  "declared_ped": false,
  "language": "en",
  "city_tier": 2
}
```
Exactly these eight fields: the seven the brief lists, plus `policy_id`.
Types: `sum_insured`, `eldest_age`, `city_tier` integers; `declared_ped`
boolean; the rest strings.

Errors: 422 (malformed id), 404 (unknown).

### `GET /policies/{policy_id}/claims?as_of=YYYY-MM-DD`
Every claim on the policy with `claim_date ≤ as_of`.

`200`:
```json
{
  "policy_id": "AUR-7000803",
  "as_of": "2025-12-31",
  "claims": [
    {"claim_id": "CLM-1000002", "claim_date": "2024-01-01",
     "claim_amount": 48200.0, "diagnosis_group": "dengue"}
  ]
}
```
- Each claim has **exactly** four fields: `claim_id`, `claim_date`,
  `claim_amount`, `diagnosis_group`. Nothing else ("and nothing else").
- **Order:** filing order = ascending `claim_id` (DATA_CARD: "assigned in
  filing order"). Not by date alone: 93 policies have two claims on the same
  date.
- `as_of` echoes the date actually used (the default when none was given).
- A known policy with no claims up to `as_of` → **200** with `"claims": []`,
  not 404 (4,071 policies have no claims at all).

Errors: 422 (malformed id or date, date out of range), 404 (unknown).

### `GET /policies/{policy_id}/summary?as_of=YYYY-MM-DD`
Over the policy's claims with `claim_date ≤ as_of`:

`200`:
```json
{
  "policy_id": "AUR-7000803",
  "as_of": "2025-12-31",
  "claims_total": 3,
  "claims_in_last_365d": 1,
  "amount_claimed_last_365d": 48200.0,
  "first_claim_date": "2024-01-01",
  "last_claim_date": "2025-06-14"
}
```
| Field | Definition |
|---|---|
| `claims_total` | count of claims with `claim_date ≤ as_of` |
| `claims_in_last_365d` | count of claims in the window |
| `amount_claimed_last_365d` | sum of `claim_amount` in the window; `0.0` when none |

Field names agreed with the client after its first acceptance run (they were
Open question #4; see `reports/lab10/defects2.md`, C1).
| `first_claim_date` | earliest `claim_date ≤ as_of`; `null` when none |
| `last_claim_date` | latest `claim_date ≤ as_of`; `null` when none |

**The 365-day window, as an inequality on dates:**

```
as_of − 365 days  <  claim_date  ≤  as_of
```

- `as_of` itself is **inside** ("that date included").
- A claim dated exactly `as_of − 365 days` is **outside** ("exactly 365 days
  earlier is outside").
- Calendar days, not "the same date last year": across a leap day the window
  is still 365 days. E.g. `as_of = 2025-02-28`: `as_of − 365 days` is
  `2024-02-29`, which is outside, so the window is `2024-03-01` …
  `2025-02-28`.

A known policy with no claims → 200 with zeros and `null` dates.

Errors: 422 (malformed id or date, date out of range), 404 (unknown).

## Never returned
From **any** endpoint, in **any** response (success or error):

| Column | Why |
|---|---|
| `rejected` | the outcome; decided later by assessors, must not reach triage |
| `approved_amount` | the outcome |
| `assessor_note_length` | the assessor's note (outcome; the Lab 8 leak) |
| `diagnosis_text` | free text as the customer wrote it; may contain personal health information |

More strongly: **only the fields named in this spec are returned.** Claims are
returned through an explicit response model, never `row.to_dict()` or
`**row`. Every other column of `claims.parquet` (e.g. `room_rent_ratio`,
`documents_complete`, `channel`) is also not returned, because the brief asks
for "id, date, amount and diagnosis group, and nothing else".

The forbidden columns are not loaded at all (see Configuration), so they cannot
leak by accident.

## Non-functional
- **Latency:** `GET /policies/{id}/summary` p95 **under 50 ms**, from the
  caller's side.
  - **How measured:** against the running **container**, from inside the
    course container (`host.docker.internal:<port>`), closed loop like Lab 9's
    `load.py`: 15 s at concurrency 1 and at concurrency 8, each request a
    random known policy and a random answerable `as_of`. Report p50, p95, p99,
    requests/s and errors.
  - **Pass:** p95 < 50 ms at concurrency 1; concurrency 8 reported.
  - This is why data is loaded and indexed at startup.
- **Image:**
  - base `python:3.12-slim`, multi-stage (`uv` from
    `ghcr.io/astral-sh/uv:0.7.15` in the builder stage only)
  - dependencies installed from `uv.lock` (`--frozen`), serving only, **plus
    pyarrow** (needed to read parquet; it is in the `train` group, not the
    base): `uv sync --frozen --no-dev --no-default-groups --group train
    --no-install-project`. No dvc, mlflow, pytest.
  - runs as a non-root user (uid 10001)
  - `HEALTHCHECK` on `/ready` using Python's `urllib` (no curl in slim)
  - listens on `0.0.0.0:8000` inside; the host port is chosen at `docker run`
    (team range 18000–18099)
  - **contains no data**: the allowlist `.dockerignore` admits only
    `labs/lab10/app.py`, `pyproject.toml`, `uv.lock`. Verified with
    `docker run --rm --entrypoint sh <image> -c "find / -name '*.parquet'"`
    → nothing.
  - data is supplied at run time on a **named Docker volume** `histdata`,
    filled with `docker cp` (no host paths: the laptop's Docker engine cannot
    see `/workspace/...`), mounted read-only:
    `docker run -d --name histsvc -p 18002:8000 -v histdata:/data:ro histsvc:lab10`
    (RUNSHEET 3.2 has the full pattern).
- **Tests pass in the container is not the image runs:** the image is built,
  started with the volume, reaches `(healthy)`, and the suite is run against it
  over HTTP.

## Decided not to do
- Authentication and authorisation (the brief: called from inside the network)
- Pagination of `/claims` (the largest policy history in the extract is 9
  claims)
- Any write endpoint; any batch endpoint
- Date formats other than `YYYY-MM-DD`; times; time zones
- Case-insensitive or whitespace-tolerant policy ids
- An `as_of` on `/policies/{id}` (the policy master is a snapshot)
- Reloading data without a restart (the nightly extract means a restart, or a
  new container, per extract)
- Returning claim outcomes or free text in any form, including counts or
  aggregates derived from them

## Open questions
These are decisions the brief leaves open. We chose; the client's acceptance
tests may disagree, and a failure here is a **spec gap**, not a defect.

1. **Out-of-range dates: 422 or 400 (or 404)?** We chose 422 ("your request is
   wrong"). The brief only says "refuse".
2. **Unknown policy: 404?** The brief says it "is not an error in our
   request". We read that as "not 422": a well-formed id we do not hold →
   404 Not Found. An alternative reading is 200 with an empty result.
3. **Response shape of `/claims`:** an object wrapping a list (ours, so
   `as_of` can be echoed) or a bare list?
4. **[CLOSED: spec gap, client's names adopted]** **Field names**
   (`claims_last_365d`, `amount_last_365d`, …) are ours; the
   brief gives none.
5. **`eldest_age`** is as of the extract, not as of any `as_of` date.
6. **A policy whose `policy_start_date` is after `as_of`:** answered normally
   (no claims yet), not refused.
7. **Amounts:** returned as stored (float rupees). Every amount in the data is
   a whole number; we do not round or convert to integer.

## Test plan (our suite, `tests/test_history.py`)
Expected values computed **from the data**, not typed in.

| Rule | Test |
|---|---|
| health / ready | 200; `ready` counts equal row counts |
| policy fields | exactly the eight fields, values equal `policies.parquet` |
| claims filter | `claim_date ≤ as_of`; count equals the data's |
| claims order | ascending `claim_id`, including a policy with two claims on one date |
| claims fields | exactly four per claim |
| no claims | known policy with none → 200, `[]`, zeros, `null` dates |
| default date | no `as_of` → same answer as `as_of=2025-12-31` |
| window boundary | claim at exactly `as_of − 365` is outside; at `as_of − 364` inside; at `as_of` inside |
| summary values | count, amount, first, last computed from the data for several policies |
| dates out of range | `2023-12-31` and `2026-01-01` → 422; `2024-01-01` and `2025-12-31` → 200 |
| malformed | id `aur-7000803`, `AUR-123`, `AUR-70008030`, `banana`; date `2025-13-01`, `2025-02-30`, `31-12-2025`, `today` → 422 |
| unknown | `AUR-9999999` → 404 |
| order of checks | malformed id **and** bad date → 422; unknown id **and** bad date → 422 |
| never returned | every response body (all endpoints, successes and errors) scanned for `rejected`, `approved_amount`, `assessor_note_length`, `diagnosis_text`, and for a sample of actual `diagnosis_text` values |
| never 500 | every malformed case returns 4xx, never 500 |
