# SPEC — Policy History service

Copy to `labs/lab10/SPEC.md` and fill it in **before any agent writes code**.
Every line of the brief should land somewhere below, or be listed under
"Decided not to do". Anything the spec leaves open, the agent will decide for
you, silently.

## Files
| Path | What |
|---|---|
| `labs/lab10/app.py` | |
| `labs/lab10/Dockerfile`, `labs/lab10/Dockerfile.dockerignore` | |
| `labs/lab10/tests/test_history.py` | our tests: this spec's contract |

## Configuration
- Where the data comes from, and when it is loaded:

## Constants
- The earliest and latest date the service will answer for, and why:

## Endpoints
For each: method and path; parameters and their validation; the exact response
fields; every error status and when it happens; the order in which checks run
(which wins, 404 or 422?).

### `GET /health`
### `GET /ready`
### `GET /policies/{policy_id}`
### `GET /policies/{policy_id}/claims`
### `GET /policies/{policy_id}/summary`
State the 365-day window as an inequality on dates, not in words.

## Never returned
The columns and fields that must never leave the service, by any endpoint:

## Non-functional
- Latency target, and **how it will be measured**:
- Image: base, user, health check, port, what is in it and what is not:

## Decided not to do
Anything in the brief you are deliberately not doing, with the reason.

## Open questions for the client
Anything the brief does not settle. The agent must not guess these.
