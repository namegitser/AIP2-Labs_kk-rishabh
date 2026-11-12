# Defect Log — Lab 10

Record every finding here: what, where, severity, and **found by** (`review`, `our tests`, `client acceptance`, or `agent`).

## Part A — Controlled Comparison (`labs/lab09/app.py` on `lab10-part-a`)

1. **Heuristic upper bounds on `length_of_stay_days`, `room_rent_ratio`, and `claims_in_last_90d`**
   - **Where:** `labs/lab09/app.py` (`Claim` schema)
   - **What:** Codex set `length_of_stay_days <= 365`, `room_rent_ratio <= 10`, and `claims_in_last_90d <= 100`. While `sum_insured` and `claim_amount` used generous domain caps (`1e8`), a real long-term ICU/rehab stay (>365 days) or high-frequency outpatient claims (>100 in 90 days) would be falsely rejected with HTTP 422.
   - **Severity:** Low / Medium (sample/heuristic cap risk; `CONCEPTS.md` advises bounding loosely and monitoring rather than refusing rare valid cases).
   - **Found by:** Review (`REVIEW_CHECKLIST.md` §2).

2. **503 readiness check not exercised against an uninitialized `STATE`**
   - **Where:** `labs/lab09/app.py` (`GET /ready`)
   - **What:** `test_contract.py` only calls `/ready` after `TestClient` runs `lifespan` startup, so the `503` branch (`if not all(key in STATE for key in ("model", "version", "load_ms"))`) and live container behavior were not exercised by the test suite.
   - **Severity:** Info / Unverified branch.
   - **Found by:** Review (`REVIEW_CHECKLIST.md` §6).

## Part C — Acceptance & Iteration (`labs/lab10/app.py`)

3. **Field naming mismatch on `GET /policies/{policy_id}`: `start_date` vs `policy_start_date`**
   - **Where:** `labs/lab10/app.py` & `labs/lab10/SPEC.md`
   - **What:** Client acceptance test `test_policy_record` expected the key `policy_start_date` (matching the column name in `policies.parquet`). Our `SPEC.md` had mapped it to `start_date`, which Codex implemented correctly per our spec.
   - **Severity:** Medium (Contract breakage with client test).
   - **Found by:** Client acceptance (`client_first_pass.txt`, 15 passed, 5 failed).
   - **Classification:** **Spec Gap** (our spec deviated from the parquet column naming instead of preserving `policy_start_date`).

4. **Field naming mismatch on `GET /policies/{policy_id}/summary`**
   - **Where:** `labs/lab10/app.py` & `labs/lab10/SPEC.md`
   - **What:** Client acceptance tests expected `claims_total`, `claims_in_last_365d`, and `amount_claimed_last_365d`. Our `SPEC.md` used `total_claims`, `claims_last_365d`, and `amount_last_365d`. Codex implemented our spec precisely.
   - **Severity:** Medium (Contract breakage on summary endpoint).
   - **Found by:** Client acceptance (`test_policy_with_no_claims`, `test_summary_fields`, `test_365_day_window_edges`, `test_summary_matches_the_extract_for_many_policies`).
   - **Classification:** **Spec Gap** (`BRIEF.md` described the metrics in prose; our spec resolved the ambiguity with different field names than the client's test suite).

## Part D — Code Review (`labs/lab10/Dockerfile` & `labs/lab10/app.py`)

5. **HEALTHCHECK spawns Python interpreter (`urllib.request`) in slim container**
   - **Where:** `labs/lab10/Dockerfile` line 15
   - **What:** Codex wrote `CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"`. Because `curl` is omitted from `python:3.12-slim` to keep the image small, invoking Python for healthchecks works without extra packages, but incurs small process startup overhead every 10 seconds.
   - **Severity:** Info / Architectural note.
   - **Found by:** Review (`REVIEW_CHECKLIST.md` §4).
