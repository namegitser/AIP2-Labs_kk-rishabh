# Lab 16 — Code guide
### What is provided, what is yours

| File | Status | What it is |
|---|---|---|
| `packs/<pack>/tools.py` | provided | the pack's tools: plain typed functions, `READ_TOOLS`, `ACTION_TOOLS` |
| `packs/common/ledger.py` | provided | where action tools record what they did |
| `server.py` | **yours** (starter) | the MCP server: TODO 1–5 |
| `contracts/<pack>.yaml` | **yours** | your contract cases (`EXAMPLE.yaml` shows the format) |
| `client.py` | **yours** (starter) | your MCP client: TODO 1–4; `as-openai` provided |
| `mcp_connect.py` | provided | opens a session over stdio or HTTP; `to_openai()` |
| `contract_test.py` | provided: **do not weaken it** | structure checks S1–S7 and your cases, through MCP |
| `second_client.py` | provided | the Agents SDK's client, compared call by call with yours |
| `cost.py` | provided | per call, per start, per prompt |

---

## §1 · `server.py`

The starter registers every function with `srv.add_tool(fn)` and nothing else.
It runs, and a client can call every tool. What it lacks is what the contract
test checks.

**TODO 2, the wrapper.** It must keep the function's signature, or the input
schema is built from `*args, **kwargs` and every parameter disappears:

```python
@functools.wraps(fn)
def wrapper(*args, **kwargs):
    out = fn(*args, **kwargs)
    if isinstance(out, dict) and "error" in out and len(out) <= 2:   # what counts as an error dict: decide
        raise ToolError(out["error"])
    return out
wrapper.__signature__ = inspect.signature(fn)
```

Look at every tool in your pack: one of them reports errors in a list
(`agritech.list_markets`), one returns an error with a hint (`insurance.get_policy_document`).

**TODO 4, descriptions.** `inspect.getdoc(fn)` removes the docstring's
indentation. Compare `as-openai` before and after.

**Structured output.** A tool whose return type the SDK can read gets an output
schema, and the result arrives in `structured_content` as well as in text. The
pack modules use `from __future__ import annotations`, so on a bare function the
SDK sees the string `"dict"` and sends text only. The contract test handles both.

## §2 · `contract_test.py`

```
S1  exposed tools = READ_TOOLS + ACTION_TOOLS         S5  every tool covered both ways
S2  description ≥ 40 characters                        S6  the prompt <pack>_assistant exists
S3  every parameter typed                              S7  the resource pack://<pack>/readme reads
S4  read tools read-only; action tools destructive     Cnn your cases, one call each
```

Expectations per case: `is_error` (required), `result_has`, `result_len_min`,
`text_contains`, `ledger_tool`. A read tool that writes to the ledger fails its
case, whatever you expected.

Over HTTP, the server was started by you, with its own `PACK_LEDGER`. Start it
with `PACK_LEDGER=/tmp/contract_<pack>.jsonl`, the file the test reads, or every
`ledger_tool` case fails.

## §3 · `mcp_connect.py`

```python
async with connect(pack="finance") as s:                    # stdio: launches labs/lab16/server.py
async with connect(url="http://127.0.0.1:18090/mcp") as s:  # HTTP: a running server
    tools = (await s.list_tools()).tools                     # .name .description .input_schema .annotations
    res = await s.call_tool("get_vendor", {"vendor_id": "V-01"})   # .is_error .content .structured_content
    r = await s.read_resource("pack://finance/readme")       # .contents[0].text
    p = await s.get_prompt("finance_assistant")              # .messages[0].content.text
```

`LAB16_SERVER=<path>` launches a different server file (the tests and Lab 17 use it).

`to_openai(tool)` turns an MCP tool into the function schema an LLM API takes,
and prefixes a destructive tool's description with `[SIDE EFFECT: needs human
approval]`. Lab 17's hand-built loop sends exactly this.

## §4 · `client.py`

Four commands to write, each a few lines on top of `connect`. `show(res)`
formats a result and marks errors.

## §5 · `cost.py`

It times the first success case of the first two read tools in your contract,
300 calls each: direct (the Python function), stdio, and HTTP. Then it starts
the server ten times, and asks Ollama how many prompt tokens each pack's tool
list adds (`prompt_eval_count` with and without the tools, `think` off). The
last part needs Ollama running and the model in `--model` pulled.
