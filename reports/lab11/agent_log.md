# Agent Log — Lab 11: The Skew

| # | Part | Agent + model | Task (one line) | Start | Done at | Wall min | Tokens in / out | Cost | Tests green? (rerun by you) | Accepted as-is / changed / rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Setup | Claude Code (Claude Opus 5.5) | resolve `git pull` blocked by untracked lab11 files: hash-compare, back up, remove, pull | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | n/a (no code) | accepted |
| 2 | Docs | Claude Code (Claude Opus 5.5) | read all Lab 11 .md files; write `labs/lab11/A-DExplainer_lab11.md` | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | n/a | to be reviewed by team |
| 3 | B2 | Claude Code (Claude Opus 5.5) | re-run damage at OUR F1-optimal threshold 0.194 (B2 had used the reference's 0.225), before retraining | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | n/a (provided script) | accepted; old 0.225 file kept |
| 4 | C1–C3 | Claude Code (Claude Opus 5.5) | `features` stage in `dvc.yaml`; `train` deps; `params.yaml` data.path + run_name; `dvc repro`; operating point; bootstrap | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | `dvc status` clean | to be reviewed by team |
| 5 | D1 | Claude Code (Claude Opus 5.5) | `labs/lab11/app.py` from Lab 9's: v2 contract, feature via `features.claims_in_last_90d`, history at startup, `/ready` reports history | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | contract v2 18/18 in-process | to be reviewed by team |
| 6 | D2–D3 | Claude Code (Claude Opus 5.5) | `Dockerfile` + allowlist `.dockerignore`; named volume for history; run on port 18003 (18001 held by an exited Lab 9 container, left untouched) | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | contract v2 18/18 vs container | to be reviewed by team |
| 7 | D4 | Claude Code (Claude Opus 5.5) | the four guards in `test_no_skew.py` (fixtures unchanged) | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | 4/4 | to be reviewed by team |
| 8 | D5 | Claude Code (Claude Opus 5.5) | two red demos, each captured, both restored; verified centred == batch − 1 on all rows | 15 Nov 2026 | 15 Nov 2026 | not recorded | not recorded | not recorded | red: 1 fail each; restored 4/4 | accepted |

**What a reviewer should check in the agent's code (we must be able to defend every line):**
- `app.py`: the feature is computed with `F.claims_in_last_90d` (module attribute, looked up per call, so guard 1's spy works); `claim_date: dt.date` makes `2025-02-30` a 422; `extra="forbid"` refuses `claims_in_last_90d` and `assessor_note_length`.
- `test_no_skew.py` guard 1 has three checks: same module object, no shadowing name, and a spy proving a request calls the shared function. Guard 3 asserts the sample has ≥ 50 claims with a later claim within 90 days, so the test cannot pass vacuously.
- Port 18003 instead of the runsheet's 18001, and resource names `claims-lab11` / `claims-history-lab11`, to avoid touching another project's container.
- Agent errors caught during the run: the first red-demo run was printed but not saved, so both were re-run into `red_demos.txt`; the grep in that capture hid DVC's "cached" lines, which is explained in the file's NOTES.
