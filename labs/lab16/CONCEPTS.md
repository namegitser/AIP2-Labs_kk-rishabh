# Lab 16 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| Host, client, server | the whole lab | T9 §3 |
| Tools, resources, prompts | Part A | T9 §3 |
| Two transports | Parts B, D | T9 §3 |
| Annotations are hints | Part A | T9 §3, §7 |
| An error the model can act on | Part A | T9 §2 |
| A contract test through the protocol | Part B | T6 §2 |
| Two clients, one server | Part C | T9 §3 |
| What the tool list costs | Part D | T9 §2 |
| Adding a server to Claude Desktop or Claude Code | Stretch 1 | T9 §3 |

---

## Host, client, server

```
  host (Claude Desktop, your agent, an IDE)
    └── client ──── one connection ────► server (your pack)
                  JSON-RPC over stdio         tools      (the model calls them)
                  or streamable HTTP          resources  (the host attaches them)
                                              prompts    (the user picks them)
```

A **host** is the application a person uses. It runs one **client** per
**server** it connects to. The server knows nothing about the model: it lists
what it offers and answers calls. That is why one server works for many hosts.

## Tools, resources, prompts

| Primitive | Who decides to use it | Your server's |
|---|---|---|
| tool | the model | the pack's functions |
| resource | the host (or the user) | `pack://<pack>/readme` |
| prompt | the user | `<pack>_assistant`, Lab 17's starting system prompt |

A tool's **name, description and input schema** are what the model sees. In mcp
2.x, `srv.add_tool(fn)` builds the schema from the type hints and uses the
docstring as the description, unless you pass `description=`.

## Two transports

- **stdio**: the client launches the server as a child process and talks over
  its stdin and stdout. Nothing listens on a port. It is how Claude Desktop runs
  local servers, and how Lab 17 runs yours: one fresh server per task run.
- **streamable HTTP**: the server listens (here on `/mcp`), and clients connect
  by URL. Many clients can share one server. It needs what any HTTP service
  needs: authentication, TLS and limits, before it leaves your laptop.

**stdout is the protocol, on stdio.** A `print()` in a tool puts a line that is
not JSON-RPC into the stream. The reference tried it: mcp 2.2's client logs a
validation error, skips the line, and the call still succeeds. A less forgiving
client drops the connection. Log to stderr.

## Annotations are hints

```python
ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)    # a read
ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False)   # an action
```

The specification calls them hints because a client cannot verify them: a
server could lie. Your own client can trust your own server. A host that
connects to a stranger's server should treat them as claims to check. Lab 17's
approval gate uses `destructive_hint` to decide what a human must see, so on
your server a wrong annotation is a security bug.

## An error the model can act on

| Server does | Client sees | The model |
|---|---|---|
| returns `{"error": "no vendor 'V-99'"}` | `is_error=False`, content mentions an error | may treat it as data |
| raises `ToolError("no vendor 'V-99'")` | `is_error=True`, "Error executing tool get_vendor: no vendor 'V-99'" | knows the call failed, and why |
| raises an arguments validation error (wrong type) | `is_error=True`, pydantic's message | knows which argument |

A good error message names what was wrong and what would be right: "no
document 'plan-diamond' (options: [...])".

## A contract test through the protocol

The pack's functions have their own tests. `contract_test.py` tests something
else: the tool **as a client receives it**, launched as a real server,
over a real transport. It catches what a unit test cannot: a tool missing from
the list, a schema without types, a lying annotation, an error that arrives as
a success.

## Two clients, one server

`second_client.py` uses the OpenAI Agents SDK's MCP client (`agents.mcp`), which
shares no code with yours. Clients differ at the edges. The one the reference
found: the SDK checks required arguments before sending, so a missing argument
fails in the client and never reaches your server.

## What the tool list costs

Every model call in an agent run carries the whole tool list. The reference
measured it with Ollama's `prompt_eval_count`, with and without the tools:
465 tokens for insurance's 5 tools, up to 752 for finance's 8. At ten calls per
run, that is 4,650–7,520 input tokens per task before anyone says anything.

## Adding a server to Claude Desktop or Claude Code

Not run by the reference: follow the application's current documentation. The
server runs in the course container, and the host launches it through
`docker compose exec` (stdio):

```json
{ "mcpServers": { "aip2-insurance": {
    "command": "docker",
    "args": ["compose", "-f", "/ABSOLUTE/PATH/TO/repo/compose.yaml", "exec", "-T", "dev",
             "python", "labs/lab16/server.py", "--pack", "insurance"] } } }
```

That is Claude Desktop's `claude_desktop_config.json`. For Claude Code, the
equivalent is `claude mcp add` with the same command after `--`. Both hosts can
also ask before every tool call. See what they do with your `destructive_hint`.
