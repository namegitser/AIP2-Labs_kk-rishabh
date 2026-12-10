# Lab 17 — Agent & Tooling Log

- **Environment & Setup:**
  - Verified `aip2-dev-1` container running, `packs/finance` contract tests passing `51/51`, Ollama reachable at `$OLLAMA_HOST/v1/models`, and `GEMINI_API_KEY` configured.
  - Used `/opt/venv/bin/python` inside `dev` container so `litellm`, `mcp`, and `agents` packages resolve cleanly under `bash -lc`.
- **Implementation Notes (`labs/lab17/agent_loop.py`):**
  - Completed TODOs 1–5 (server `destructive_hint` discovery, `litellm.acompletion`, `tool_calls` history preservation, JSON parse + human denial error handling, MCP `call_tool`).
  - Added `--pattern verify` (`AGENT_PATTERN=verify`) for Part D: pre-action KYC/duplicate/vendor verification pause before the first destructive tool call + exponential backoff on transient `ServiceUnavailableError` / `RateLimitError`.
- **Implementation Notes (`labs/lab17/sdk_agent.py`):**
  - Converted `stdio_params(pack, ledger)` (`StdioServerParameters`) into the `dict` format expected by `MCPServerStdio(params=...)`.
  - Fixed `_needs_approval` to read `destructive_hint` (with `destructiveHint` fallback) from `tool.annotations`.
  - Formatted `trace` entries as `{"tool": name, "error": False}` dicts to match `run_tasks.py`'s metrics collector.
- **Verification:**
  - All Part A, B, C, and D runs executed against `packs/finance` via `labs/lab17/run_tasks.py` and logged under `reports/lab17/` and `labs/lab17/results/`.
