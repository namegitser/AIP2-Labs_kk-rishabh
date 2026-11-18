# Agent Log — Lab 12: Ship It Continuously

| # | Part | Agent + model | Task (one line) | Start | Done at | Wall min | Tokens in / out | Cost | Tests green? (rerun by you) | Accepted as-is / changed / rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Setup | Antigravity (Gemini 2.5 Pro) | Set up registry (18050) & router (18080); register and launch self-hosted actions runner in `aip2-dev-1` | 18 Nov 2026 | 18 Nov 2026 | 20m | not recorded | not recorded | runner online | accepted |
| 2 | Part A | Antigravity (Gemini 2.5 Pro) | Authored `.github/workflows/ci.yml` and `labs/lab12/gate.yaml`; verified YAML syntax | 18 Nov 2026 | 18 Nov 2026 | 35m | not recorded | not recorded | green in 5m 32s | accepted |
| 3 | Part B | Antigravity (Gemini 2.5 Pro) | Executed 4 sequential red builds (lint, reproduce, test, eval-gate); recorded times and messages in `red_builds.md` | 18 Nov 2026 | 18 Nov 2026 | 30m | not recorded | not recorded | all 4 red builds caught | accepted |
| 4 | Part C (3.1) | Antigravity (Gemini 2.5 Pro) | Fixed `canary_check.py` line 88 (`load_history()`); executed 5 noise trial runs into `noise.txt` | 18 Nov 2026 | 18 Nov 2026 | 15m | not recorded | not recorded | 5 runs complete | accepted |
| 5 | Part C (3.2) | Antigravity (Gemini 2.5 Pro) | Implemented the 4 rules of `judge()` in `labs/lab12/canary_check.py`; verified promotion in CI | 18 Nov 2026 | 18 Nov 2026 | 20m | not recorded | not recorded | promoted in 40.6s | accepted |
| 6 | Part C (3.3) | Antigravity (Gemini 2.5 Pro) | Injected latency regression in `app.py`; verified Canary tripped rollback in 1.7s (`canary_caught.txt`) | 18 Nov 2026 | 18 Nov 2026 | 15m | not recorded | not recorded | CI red (deploy failed) | accepted |
| 7 | Part C (3.4) | Antigravity (Gemini 2.5 Pro) | Reverted latency regression; verified CI green and good release promoted (`promoted.txt`) | 18 Nov 2026 | 18 Nov 2026 | 15m | not recorded | not recorded | promoted in 40.7s | accepted |
| 8 | Part D (4.1) | Antigravity (Gemini 2.5 Pro) | Timed emergency local rollback: 8.1s (`rollback.txt`) | 18 Nov 2026 | 18 Nov 2026 | 5m | not recorded | not recorded | verified on /ready | accepted |
| 9 | Part D (4.2) | Antigravity (Gemini 2.5 Pro) | Measured CI/CD git revert timing: 192s (`revert.txt`) | 18 Nov 2026 | 18 Nov 2026 | 10m | not recorded | not recorded | promoted in 3m 12s | accepted |
| 10 | Part D (4.3) | Antigravity (Gemini 2.5 Pro) | Conducted 60s load test with 8 concurrent workers during dual rollbacks (`load_during_release.txt`) | 18 Nov 2026 | 18 Nov 2026 | 10m | not recorded | not recorded | 1,267 reqs, 0 dropped | accepted |
| 11 | Synthesis | Antigravity (Gemini 2.5 Pro) | Authored `reports/lab12/report.md`, `CONTRIBUTIONS.md`, tagged `lab12` and pushed | 18 Nov 2026 | 18 Nov 2026 | 15m | not recorded | not recorded | all deliverables verified | accepted |

**What a reviewer should check in the agent's code:**
- `ci.yml`: All 6 stages run sequentially on `[self-hosted, aip2]`. `image` and `deploy` are strictly gated to `main` branch.
- `gate.yaml`: Contains four sourced bounds (AUC floor 0.905, AUC ceiling 0.950, cost max ₹500, bad claims max 10), answering *still good? still worth it? suspiciously good?*
- `canary_check.py`: `judge()` evaluates sample sufficiency ($n \ge 20$), error rates, latency against baseline ($p_{95} \le \max(2.2 \times \text{baseline}, \text{baseline} + 15\text{ms})$), and prediction fidelity ($\le 0.001$).
- `deploy.py`: Verified `rescore()` calls `svc.load_history()` so offline in-process rescoring succeeds.
