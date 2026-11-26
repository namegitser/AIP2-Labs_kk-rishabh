# Lab 16 — Agent Log

- **Starter Baseline (`A1`)**: Observed `19/37` checks passing (`8 S4`, `7 S5`, `S6`, `S7`, `C02`). Diagnosed each failure before modifying `server.py`.
- **Signature Preservation (`A2`)**: Verified via `client.py as-openai` that `@functools.wraps` + `wrapper.__signature__ = inspect.signature(fn)` preserved all parameter names and types cleanly.
- **Broken-on-Purpose Verification (`B3`)**: Confirmed `broken.txt` failed for the exact right reasons (`S4 record_match`, `C04`, `C13`, `C15`, `C16` returning `is_error=False`), then restored `server.py` and re-verified `51/51 checks pass`.
- **Two-Client Edge Case (`C2`)**: Confirmed `validate_gstin({})` failed client-side in `agents.mcp` and server-side in `client.py`.
- **Cost Benchmark (`D1`)**: Executed `cost.py --model granite4:latest` on a quiet machine with Ollama running cleanly (`969 tokens/call` for `finance`, `4.38 s` stdio start, `6.3–26.0 ms` per call).
