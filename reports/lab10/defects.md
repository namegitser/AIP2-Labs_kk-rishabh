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
