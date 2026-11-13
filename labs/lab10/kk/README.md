# KK's Lab 10 version (kept alongside the team's)

The team's submitted Lab 10 is at the standard paths (`labs/lab10/SPEC.md`,
`app.py`, `tests/`, `Dockerfile`, `reports/lab10/…`) and matches
`reports/lab10/report.md`. This folder and `reports/lab10/kk/` keep KK's
independent version of the same lab, so both can be compared.

| Here | What |
|---|---|
| `SPEC.md` | KK's spec from the brief, incl. open questions and the C1 field-name fix |
| `tests/test_history.py` | 89 tests, expected values computed from the data |
| `app.py`, `Dockerfile`, `Dockerfile.dockerignore` | the agent's service built from this spec |
| `CLAUDE.md` | the agent rules file as it was in KK's working copy |
| `../../../reports/lab10/kk/` | `defects.md` (Parts A, C, D), `agent_log.md`, red/green, client and load outputs |
| `../A-DExplainer.md`, `../lab10-explainer.md` | the study guides |

Results of this version: our tests 89/89; client acceptance 16/20 on first
pass (one spec gap, summary field names) → 20/20 in-process and against the
container; summary p95 11.3 ms (1 client) / 33.1 ms (8 clients).

**To run this version**, the files must be at the standard paths (the test
file loads `labs/lab10/app.py`, the Dockerfile copies it). Use the branch that
has them there:

```bash
git switch lab10-kk~1     # KK's version before it was moved into kk/
```

or copy `kk/app.py` and `kk/tests/test_history.py` over the team's in a
scratch branch. Do not run `kk/tests` against the team's `app.py`: the two
specs use different conventions in places.
