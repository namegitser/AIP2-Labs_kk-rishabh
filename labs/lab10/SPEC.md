# SPEC — Policy History service

## Files
| Path | What |
|---|---|
| `labs/lab10/app.py` | FastAPI service exposing policy, claims-as-of, and summary-as-of endpoints with startup pre-indexing |
| `labs/lab10/Dockerfile`, `labs/lab10/Dockerfile.dockerignore` | Multi-stage `python:3.12-slim` image, non-root `uid 10001`, `/ready` `HEALTHCHECK`, allowlist `.dockerignore`, no data baked in (`DATA_DIR=/data` mounted at runtime) |
| `labs/lab10/tests/test_history.py` | Executable contract tests derived directly from this spec and `data/claims/*.parquet` |
| `pyproject.toml`, `uv.lock` | Move `pyarrow` from `train` group to base `[project] dependencies` so the slim serving image can read Parquet files |

## Configuration
- **Data source (`DATA_DIR`):** Environment variable `DATA_DIR` (default `/data` inside the container; `data/claims` when running locally in dev container). Reads `policies.parquet` and `claims.parquet` from `DATA_DIR`.
- **When loaded (startup `lifespan`):** Loaded **once at startup** in FastAPI `lifespan`, never per-request.
  - Only the required columns are read from disk (`pd.read_parquet(..., columns=[...])`):
    - `policies.parquet`: `policy_id`, `plan`, `sum_insured`, `policy_start_date`, `eldest_age`, `declared_ped`, `language`, `city_tier`.
    - `claims.parquet`: `claim_id`, `policy_id`, `claim_date`, `claim_amount`, `diagnosis_group`.
  - Pre-sort claims in filing order (`claim_id` ascending, which `DATA_CARD.md` guarantees is filing order) and pre-index per `policy_id` in Python dicts at startup so requests run in $O(1)$ lookup without scanning the 45,365-row DataFrame per request.
  - Do **not** hold forbidden outcome/PHI columns (`rejected`, `approved_amount`, `assessor_note_length`, `diagnosis_text`) in memory.

## Constants
- **Earliest valid `as_of` date:** `2024-01-01` (inclusive). Claims history in the extract begins 1 Jan 2024.
- **Latest valid `as_of` date (extract date):** `2025-12-31` (inclusive). Nightly extract was taken on 31 Dec 2025.
- **Default `as_of` date:** When `as_of` query parameter is omitted (`None`), default to `2025-12-31` (the latest date in the extract).
- **`policy_id` format:** Must match regex `^AUR-\d{7}$` (e.g., `AUR-7000803`).

## Endpoints
**Global Validation & Error Precedence (applies to all `/policies/{policy_id}...` routes):**
1. **Input validation (`422 Unprocessable Entity`) runs BEFORE policy lookup (`404 Not Found`)**:
   - Invalid `policy_id` format (does not match `^AUR-\d{7}$`) $\rightarrow$ `422`.
   - Invalid `as_of` date format (not valid `YYYY-MM-DD`) $\rightarrow$ `422`.
   - Out-of-range `as_of` date (`as_of < 2024-01-01` or `as_of > 2025-12-31`) $\rightarrow$ `422` (never silent empty results).
2. **Policy existence (`404 Not Found`):**
   - Well-formed `policy_id` + valid `as_of`, but `policy_id` is not in `policies.parquet` $\rightarrow$ `404` with JSON detail.
3. **Readiness (`503 Service Unavailable`):**
   - Before startup data load finishes, `/ready` returns `503`.

### `GET /health`
- **Response (`200`):** `{"status": "ok"}`. Always `200` while process is alive.

### `GET /ready`
- **Response (`200`):** `{"status": "ready", "policies": <int>, "claims": <int>, "load_ms": <float>}` once `policies` and `claims` are indexed in memory.
- **Error (`503`):** If startup data is not loaded yet.

### `GET /policies/{policy_id}`
- **Path parameter:** `policy_id: str` (validated against `^AUR-\d{7}$`).
- **Response (`200`):**
  ```json
  {
    "policy_id": "AUR-7000803",
    "plan": "gold",
    "sum_insured": 500000,
    "policy_start_date": "2021-04-15",
    "eldest_age": 48,
    "declared_ped": false,
    "language": "en",
    "city_tier": 1
  }
  ```
  *(Note: `policy_start_date` from parquet is returned as ISO `YYYY-MM-DD` string).*
- **Errors:** `422` (malformed `policy_id`), `404` (unknown well-formed `policy_id`).

### `GET /policies/{policy_id}/claims`
- **Path parameter:** `policy_id: str` (`^AUR-\d{7}$`).
- **Query parameter:** `as_of: date | None = None` (`YYYY-MM-DD`, defaults to `2025-12-31`; must satisfy `2024-01-01 <= as_of <= 2025-12-31`).
- **Filter & Order:** All claims for `policy_id` with `claim_date <= as_of`, ordered by filing order (`claim_id` ascending). If the policy exists and has zero claims on or before `as_of`, returns `200` with `"claims": []`.
- **Response (`200`):**
  ```json
  {
    "policy_id": "AUR-7000803",
    "as_of": "2025-12-31",
    "claims": [
      {
        "claim_id": "CLM-...",
        "claim_date": "2024-05-12",
        "claim_amount": 45000.0,
        "diagnosis_group": "cardiac"
      }
    ]
  }
  ```
- **Errors:** `422` (malformed `policy_id` or invalid/out-of-range `as_of`), `404` (unknown well-formed `policy_id`).

### `GET /policies/{policy_id}/summary`
- **Path parameter:** `policy_id: str` (`^AUR-\d{7}$`).
- **Query parameter:** `as_of: date | None = None` (defaults to `2025-12-31`; must satisfy `2024-01-01 <= as_of <= 2025-12-31`).
- **365-day window inequality:**
  $$\text{as\_of} - 365\text{ days} < \text{claim\_date} \le \text{as\_of}$$
  Equivalently: `as_of - timedelta(days=364) <= claim_date <= as_of` (365 calendar days ending on `as_of` inclusive; a claim dated exactly `as_of - 365 days` is **excluded**).
- **Totals:** Computed over all claims of `policy_id` with `claim_date <= as_of`.
  - If 0 claims on or before `as_of`: `claims_total = 0`, `claims_in_last_365d = 0`, `amount_claimed_last_365d = 0.0`, `first_claim_date = null`, `last_claim_date = null`.
- **Response (`200`):**
  ```json
  {
    "policy_id": "AUR-7000803",
    "as_of": "2025-12-31",
    "claims_total": 2,
    "claims_in_last_365d": 1,
    "amount_claimed_last_365d": 45000.0,
    "first_claim_date": "2024-03-10",
    "last_claim_date": "2025-08-22"
  }
  ```
- **Errors:** `422` (malformed `policy_id` or invalid/out-of-range `as_of`), `404` (unknown well-formed `policy_id`).

## Never returned
These columns exist in `claims.parquet` and must **never** be loaded into memory or returned in any response or error message:
- `rejected`
- `approved_amount`
- `assessor_note_length`
- `diagnosis_text`

## Non-functional
- **Latency target & measurement:** `GET /policies/{policy_id}/summary` **p95 < 50 ms** under 8 concurrent clients, measured against the running container via `python labs/lab10/load_summary.py --concurrency 8`. Achieved by pre-indexing per-policy claims at startup in `lifespan`.
- **Image:**
  - Base: `python:3.12-slim` (multi-stage build with `uv`, serving dependencies only).
  - User: non-root (`uid 10001`).
  - Port: `8000` inside the container (published to host port `18002` at run time).
  - Healthcheck: `HEALTHCHECK` calling `http://127.0.0.1:8000/ready` using Python `urllib.request`.
  - Data: **Never** copied into the image (excluded by allowlist `Dockerfile.dockerignore`). Mounted read-only at `/data` via Docker volume `histdata` (`-v histdata:/data:ro`, `DATA_DIR=/data`).

## Decided not to do
- **Authentication / API keys:** Brief states internal network HTTP JSON calls only; no auth layer specified.
- **Pagination on `/claims`:** Each policy has only a small handful of claims over 2024–2025, so returning the full list per policy is bounded and fast.
- **Automatic nightly reload while running:** Nightly extract is mounted into a fresh container or restarted; live file watching is out of scope.

## Open questions for the client
1. Exact JSON field names for `/policies/{id}`, `/claims`, and `/summary` (e.g., `start_date` vs `policy_start_date`, `claim_amount` vs `amount`, `claims_last_365d` vs `recent_claims`, wrapped `{"claims": [...]}` vs bare list)—chosen clear names matching `BRIEF.md` and `DATA_CARD.md`; will verify against client acceptance tests in Part C.
2. Whether `as_of` before `policy_start_date` (while still $\ge$ `2024-01-01`) should return `200` with 0 claims or `422`—spec treats `2024-01-01..2025-12-31` as the data-extract truth window and returns `200` with 0 claims if the policy simply had no claims yet.
