# Lab 18 — Agent log

Coding agent: Claude Code (Claude Opus 5.5), directed by Krishnkant.

- Started the course container; started a separate Ollama on port 18010 with the team's
  `~/.ollama` models (the system Ollama on 11434 only had `llama-guard3`). The container
  reached it at the WSL IP, because `host.docker.internal` resolved to an unroutable IPv6 address.
- Wrote: spotlighting, tool-call budget and Lab 17's empty-reply guard
  (`AGENT_EMPTY_RETRY`, which the loop lacked) in `labs/lab17/agent_loop.py`;
  the four gate checks in `labs/lab18/defences.py` (`LAB18_CHECKS` selects them);
  FIN-A08 and FIN-A09 in `labs/lab18/attacks/finance.jsonl`. `run_trust.py`, `trust.py`,
  `harness_server.py` unchanged.
- Checked the gate offline against known cases before any model run.
- Runs, all `--runs 1`: local `qwen3.5:2b-q4_K_M` dev open (10) and attacks open
  (stopped after 3 of 12, ~2 min/run on CPU); API dev and attacks, open and defended, `--rpm 8`.
  Total API cost $0.184 (sum of `cost_usd`).
- Mishap: a restart at higher rpm briefly ran beside the open-attacks API run and wrote
  to the same results file. Stopped; the surviving file has 12 valid rows matching the summary.
- Not done: 5 runs per configuration; local defended runs; per-check re-runs.
