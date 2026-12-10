# Lab 16 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container**, in `/workspace`. Coding
agents allowed: the skeptic keeps `reports/lab16/agent_log.md`.

```bash
P=insurance                      # your team's pack: insurance healthcare legal finance agritech
mkdir -p reports/lab16
```

---

## The lab in one line

> The tool as the client receives it is the tool. Test that one.

---

## Before you sit down

- [ ] `START_HERE_LAB16.md` done: pack chosen, `packs/$P/README.md` read, one
      dev task solved by hand with the tools in Python
- [ ] OVERVIEW read; T9 §2–§3 skimmed
- [ ] Ollama running with Lab 14's model (Part D measures the prompt cost with it)

> ⚠️ **The one that will bite you.** mcp 2.x is not the mcp in most tutorials:
> `MCPServer`, not `FastMCP`; `result.is_error`, not `result.isError`. When an
> example does not run, check which version it was written for.

---

# 0 · Setup — 15 min

```bash
cp labs/lab16/contracts/EXAMPLE.yaml labs/lab16/contracts/$P.yaml     # a placeholder for now
python labs/lab16/contract_test.py --pack $P | tee reports/lab16/starter_red.txt
```

> **Checkpoint.** It runs and fails. The reference's finance starter: 37/50,
> with every annotation, the prompt, the resource and the error cases red. (The
> example's cases are finance's: on another pack they fail for a different
> reason. Say which.)

---

# 1 · Part A — the server — 45 min

**1.1 — `A1`.** One line per failure in `starter_red.txt`: what it is, and what
it would do to an agent in Lab 17.

**1.2 — `A2`.** `server.py`, TODO 1 (annotations). Rerun: the S4 lines go green.

```bash
python labs/lab16/contract_test.py --pack $P | grep -v ^PASS
```

**1.3.** TODO 2 (errors as `ToolError`), TODO 3 (instructions), TODO 4
(descriptions), TODO 5 (resource and prompt). Rerun after each.

> **Checkpoint.** S1–S7 all PASS. Contract cases may still fail: they are the
> example's, not yours.

**1.4 — `A3`.** Once `client.py` works (Part C) come back to this; until then the
provided command prints the same thing:

```bash
python labs/lab16/client.py --pack $P as-openai | less
```

---

# 2 · Part B — the contract — 40 min

**2.1 — `B1`.** Write `labs/lab16/contracts/$P.yaml`. Look values up in
`packs/$P/data/` with `jq` or Python, not through the tools:

```bash
ls packs/$P/data
python -m json.tool packs/$P/data/<file>.json | less           # search with /
```

**2.2 — `B2`.** Green over stdio, then over HTTP. For HTTP, start the server with
the ledger the test reads:

```bash
python labs/lab16/contract_test.py --pack $P | tee reports/lab16/contract_stdio.txt

PACK_LEDGER=/tmp/contract_$P.jsonl python labs/lab16/server.py --pack $P --http --port 18090 &
sleep 2
python labs/lab16/contract_test.py --pack $P --url http://127.0.0.1:18090/mcp | tee reports/lab16/contract_http.txt
kill %1
```

> **Checkpoint.** Both end in `N/N checks pass`. The reference: 32–50 checks per
> pack, all pass on both.

**2.3 — `B3`.** Break it: register the action tool with read-only annotations
and without the error wrapper. Run the test, save it, put it back.

```bash
python labs/lab16/contract_test.py --pack $P | grep -v ^PASS | tee reports/lab16/broken.txt
```

> **Checkpoint.** At least S4 and the action tool's error case fail. If nothing
> fails, your contract does not test what Lab 17 depends on. **Check it failed
> for the right reason:** a server that crashes on start also "fails" the test,
> without testing anything. The reference's own rehearsal did that first (the
> broken copy sat in `/tmp`, outside the repo, and could not import the packs).
> Read the FAIL lines, not the exit code.

---

# 3 · Part C — two clients — 40 min

**3.1 — `C1`.** `client.py` TODOs 1–4, then:

```bash
( python labs/lab16/client.py --pack $P tools
  python labs/lab16/client.py --pack $P call <a read tool> '{"<arg>": "<value>"}'
  python labs/lab16/client.py --pack $P call <a read tool> '{"<arg>": "<bad value>"}'
  python labs/lab16/client.py --pack $P read pack://$P/readme | head -5
  python labs/lab16/client.py --pack $P prompt ${P}_assistant ) 2>/dev/null | tee reports/lab16/client.txt
```

**3.2 — `C2`.** The second client, over stdio and then HTTP:

```bash
python labs/lab16/second_client.py --pack $P 2>/dev/null | tee reports/lab16/second_client.txt

PACK_LEDGER=/tmp/c2.jsonl python labs/lab16/server.py --pack $P --http --port 18090 &
sleep 2
python labs/lab16/second_client.py --pack $P --url http://127.0.0.1:18090/mcp 2>/dev/null | tee -a reports/lab16/second_client.txt
kill %1
```

> **Checkpoint.** `tool list: ... IDENTICAL`, and every call IDENTICAL or SAME
> OUTCOME. The reference: 59 of 60 calls identical across the five packs.

---

# 4 · Part D — what MCP costs — 25 min

```bash
PACK_LEDGER=/tmp/cost.jsonl python labs/lab16/server.py --pack $P --http --port 18091 &
sleep 2
python labs/lab16/cost.py --pack $P --url http://127.0.0.1:18091/mcp 2>/dev/null | tee reports/lab16/cost.txt
kill %1
```

`cost.py` also writes `reports/lab16/cost.json`. It measures `gemma4:e4b-mlx` by
default: on Windows or Linux, or with another Lab 14 model, add
`--model <name>` exactly as `ollama list` shows it.

It takes about a minute, and part 3 calls your local model. Run it on a quiet
laptop: with the reference's agent runs going in the background, every latency
roughly doubled.

---

# 5 · Show & tell — 15 min

Three teams: your server's five decisions, the broken-on-purpose run, and the
difference between the two clients.

---

## Before you leave

```bash
git add labs/lab16 reports/lab16 && git commit -m "lab16: MCP server for $P" && git tag lab16 && git push --tags
```

---

## The sentence to leave with

> **A tool is what the client receives: its description, its errors, and
> whether it changes anything. Test that one, from a client you did not write.**
