# Lab 16 — Tools as a Standard (`finance` pack)

**Pack:** `finance` (Vendor Payment Reconciliation & KYC — 8 tools: 7 read, 1 action)  
**Transport & Runtime:** `mcp` 2.x (`MCPServer`), OpenAI Agents SDK (`agents.mcp`), Ollama `granite4:latest`

---

## 1. The Server's Five Decisions (`Part A`)

| Decision (`server.py`) | What We Implemented | What It Would Cost Lab 17 If Wrong |
|---|---|---|
| **1. Annotations (`S4`)** | Tagged 7 tools `read_only_hint=True`; tagged `record_match` `read_only_hint=False, destructive_hint=True`. | Lab 17's approval gate checks `destructive_hint`. Mislabeling `record_match` as read-only lets the agent mutate the payment ledger **without human approval** (a security bug). |
| **2. Error Wrapping (`ToolError`)** | Wrapped tools with `_wrap_errors` (preserving `__signature__`) to convert `{"error": ...}` dicts into `raise ToolError(...)`. | Without it, `V-99` or division-by-zero arrives with `is_error=False` (`C02` starter failure), so the model mistakes error text for valid data instead of retrying. |
| **3. Server Instructions** | Added concise `MCPServer(..., instructions=...)` telling the model to read `get_policy()` first, use `calc`, and verify conditions. | Without upfront guidance, the model guesses rupee totals in its head or ignores KYC/GSTIN policy gates. |
| **4. Clean Descriptions** | Used `inspect.getdoc(fn)` and clarified `get_vendor`'s `vendor_id` format (`e.g. 'V-01'; call list_vendors first`). | Ambiguous IDs cause wasted failed calls when the model only knows a vendor's name ("Kaveri Office Supplies"). |
| **5. Resource & Prompt (`S6`, `S7`)** | Registered `pack://finance/readme` and `finance_assistant`. | Without them, Lab 17's agent starts with no system prompt and hosts cannot attach the domain rulebook. |

---

## 2. The Contract (`Part B`)

- **Coverage**: Authored [contracts/finance.yaml](../../labs/lab16/contracts/finance.yaml) from raw `packs/finance/data/*.json` (16 cases across all 8 tools).
- **Partner's Most Critical Case (`C15`)**: Cross-vendor mismatch—attempting to reconcile `V-01`'s payment (`PAY-0061`) against `V-17`'s invoice (`INV-0002`). Verified it fails with `is_error=True` (`"different vendor"`) and writes nothing to the ledger.
- **Both Transports Green**: **`51/51 checks pass`** over `stdio` (`p50 = 15.9 ms`) and `streamable HTTP` (`p50 = 16.8 ms`).
- **Broken on Purpose (`broken.txt`)**: Mislabeling `record_match` as read-only and removing `_wrap_errors` caused **5 immediate failures** (`S4`, `C04`, `C13`, `C15`, `C16`; `46/51 pass`), proving the contract catches silent failures and lying annotations.

---

## 3. Two Clients, One Server (`Part C`)

- Ran our own [client.py](../../labs/lab16/client.py) (`C1`) and the OpenAI Agents SDK's `second_client.py` (`C2`) over both `stdio` and `HTTP`:
  - **Tool list**: 8 tools exposed via both clients — **100% IDENTICAL** (names, descriptions, input schemas).
  - **Calls**: **15 / 16 calls IDENTICAL**; **1 / 16 (`validate_gstin({})`)** reached the **SAME OUTCOME (error)** with different messages:
    - **Agents SDK**: Rejected **client-side** before sending (`missing required parameters`).
    - **Our client (`mcp_connect`)**: Sent `{}` to `server.py` and received Pydantic's server-side validation error.
- **Takeaway (`C3`)**: Client-side validation is faster and saves a wasted round-trip, while server-side validation remains essential as the security backstop.

---

## 4. What MCP Costs (`Part D` — `granite4:latest`)

| Cost Dimension | Measured (`finance`, 8 tools) | Impact on a 2–10 Model Call / 1–8 Tool Call Agent Run |
|---|---|---|
| **Per-Call Protocol Overhead** | `stdio`: `6.3–15.4 ms` p50; `HTTP`: `23.8–26.0 ms` p50 (vs `<0.03 ms` direct) | **Negligible.** 8 tool calls add **< 0.21 s** total—invisible next to multi-second LLM inference. |
| **Server Start (`stdio`)** | **4.38 s** median (max 4.98 s) across 10 runs | **Small fixed cost** per task run (zero if using a persistent HTTP server). |
| **Tool Schemas in Prompt** | **969 tokens per call** (`3,736 bytes`, largest of all 5 packs) | **Dominant cost.** Over 10 model calls, **9,690 input tokens** are consumed solely by tool definitions. |

---

## 5. Surprise & Negative Result

- **Surprise**: Across all 5 packs measured by `cost.py`, `finance` has the **heaviest prompt schema footprint (969 tokens/call)**—more than double the token count of `insurance` (575 tokens) despite having only 3 more tools, because `list_invoices`, `list_payments`, and `record_match` carry rich multi-parameter schemas.
- **Negative Result**: On Windows Docker bind-mounts, spawning a fresh `stdio` MCP server takes **4.38 s** (nearly 9× slower than the 0.51 s Linux/Mac reference), making persistent `HTTP` servers noticeably snappier for interactive multi-run debugging.
