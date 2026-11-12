# Contributions — Lab 10: Build It with an Agent

**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  

---

## Team Sign-off

| Name | Role in Lab 10 | Signature |
|---|---|---|
| **Rishabh Gupta** | Environment setup (WSL2, Node, Codex CLI), authoring `SPEC.md` and red contract tests (`test_history.py`), agent orchestration, acceptance testing, defect classification & audit | Signed |
| **Krishnkant (namegitser)** | Part A review checklist audit, load benchmark analysis (`load.txt`), token economics & wall-clock comparison, report synthesis | Signed |

---

## Detailed Task Breakdown

- **Part 0 (Setup):** Configured WSL2 Ubuntu environment with Node.js v22 and Codex CLI (`v0.167.1`). Bound Docker group socket permissions (`DOCKER_GID`). Configured root `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` with team rules. Initialized tracking logs (`reports/lab10/agent_log.md` and `reports/lab10/defects.md`).
- **Part A (Controlled Comparison):** Reset `labs/lab09/app.py` on throwaway branch `lab10-part-a`. Prompted Codex CLI to implement the 15-test contract. Completed in 8 min total (~5 min agent + 3 min review) using 18,764 tokens vs. ~59 min manual build in Lab 9. Performed 6-point checklist review, logged heuristic cap defects in `defects.md`, and safely discarded the branch to protect Lab 9 codebase.
- **Part B (Spec and Red Tests):** Inspected warehouse extracts (`data/claims/policies.parquet` and `claims.parquet`). Authored comprehensive `labs/lab10/SPEC.md` resolving all ambiguities from `BRIEF.md`. Implemented 13 contract tests in `labs/lab10/tests/test_history.py`. Executed tests red (`13 errors in 3.58s` saved to `reports/lab10/tests_red.txt`), committed and pushed to `main` before `app.py` was created.
- **Part C (Agent Build & Acceptance):** Prompted Codex CLI to implement `labs/lab10/app.py`, `Dockerfile`, and `Dockerfile.dockerignore`. Built image `histsvc:lab10` and mounted `histdata` volume to container `histsvc` on port 18002. Independently verified 13/13 contract tests green (`reports/lab10/tests_green.txt`). Executed blind client acceptance tests (15/20 on first pass in `reports/lab10/client_first_pass.txt`). Classified 2 spec gaps in `defects.md`, updated `SPEC.md` and tests, and prompted Codex to align schemas. Achieved 20/20 green in both in-process (`client_final_inprocess.txt`) and container modes (`client_final_container.txt`).
- **Part D (Review, Load & Delivery):** Conducted full `REVIEW_CHECKLIST.md` audit across git diff since spec commit. Executed concurrent load benchmarks (`load_summary.py` at $c=1$ and $c=8$), confirming p95 latency of 22.3 ms (< 50 ms threshold). Synthesized comprehensive findings in `reports/lab10/report.md`, finalized reflections in `agent_log.md`, tagged release `lab10`, and pushed to GitHub.
