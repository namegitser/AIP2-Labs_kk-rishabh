# Lab 16 — Tools as a Standard
### Note for students · read before the lab

> **In one line.** Your team's domain pack becomes an MCP server: every tool
> contract-tested through the protocol, honest about which tools change the
> world, and working unchanged from two different clients, your own and the
> OpenAI Agents SDK's.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

Until now every lab has been Aurora. In January your partner will not be an
insurer you know: it will be a hospital, a law firm, a finance team or a farm
co-operative, with systems you have never seen. So from here each team takes
one partner's systems, a "pack", and works for that partner through Lab 18;
your capstone brief will usually continue the same pack. And the first thing
any partner's platform team asks for, before anyone builds an agent, is the
tools, in a form they can review and test.

Arc C builds an agent in three steps. Lab 16 gives it tools, Lab 17 gives it a
loop, and Lab 18 checks what it did. This lab is the first step, and it decides
what the other two can do.

A tool an agent calls is an API with an unusual client: a model that reads the
tool's description, guesses its arguments, and trusts what comes back. Two
things follow. The description and the error messages are part of the
interface, because the model acts on them. And a tool that changes something,
such as referring a claim or sending an SMS, must say so in a form a client can
check, because Lab 17 puts a human approval in front of exactly those tools.

MCP (the Model Context Protocol) is the standard way to publish tools so that
any client can use them: Claude Desktop, Claude Code, an IDE, an agent SDK, or
thirty lines of your own. The same server works for all of them. So the lab's
questions are:

1. **Is every tool correct, through the protocol?** Not the Python function: the
   tool as a client receives it, including its errors.
2. **Does the server tell the truth about itself?** Descriptions, parameter
   types, and which tools have side effects.
3. **Is it really a standard?** The same server file, unchanged, used from two
   clients that share no code, with the same results.
4. **What does the standard cost?** Per call, per server start, and in the model's
   prompt, on every call, for the rest of the agent's life.

**Where it sits.** Lab 17 runs an agent against the server you build today, and
Lab 18 evaluates and hardens that agent.

---

## The five packs

Your team works with one pack for Labs 16–18 (`packs/README.md`). Each pack has
synthetic data, plain Python tools, one **action** tool with a side effect, and
tasks with checks.

| Pack | Domain | The action |
|---|---|---|
| `insurance` | Aurora claims assistant: policy search plus the reference claims model from Labs 8–13 | `refer_claim` |
| `healthcare` | Clinical-trial eligibility screening | `refer_to_investigator` |
| `legal` | Contract clause extraction and risk flagging | `flag_for_counsel` |
| `finance` | Vendor payment reconciliation and KYC | `record_match` |
| `agritech` | Crop and price advisory in Hindi and English | `send_advisory` |

---

## What you will build

- **The server** (`server.py`): the pack's tools with honest annotations, errors
  a model can act on, a resource and a prompt, over stdio and streamable HTTP
- **The contract** (`contracts/<pack>.yaml`): at least one success case and one
  error case for every tool, run through MCP by the provided test
- **Your client** (`client.py`): list, call, read and prompt, in about thirty lines
- **The cost sheet**: what MCP adds per call, per start and per prompt, measured

---

## How to approach it

**Start red.** The starter server runs and fails the contract test in specific
places. Read every failure before you write a line.

**Write the contract from the data, by hand.** An expected value copied from the
tool you are testing proves only that the tool agrees with itself.

**Break it on purpose.** Mislabel your action tool as read-only and run the test.
If nothing fails, your contract is not testing what Lab 17 depends on.

**Read what the model will read.** `client.py as-openai` prints the tool list as
the model receives it. Read it as if you knew nothing about the pack.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T9 §2**: a tool is a contract | The model acts on descriptions and errors | Parts A–B |
| **T9 §3**: MCP | Host, client, server; tools, resources, prompts; two transports | the whole lab |
| **T9 §3**: annotations are hints | A client decides what to trust | Part A, TODO 1 |
| **T9 §7**: least privilege, human approval | Side effects are declared, then gated | Part A; Lab 17 |
| **T6 §2**: contract tests | Test the interface, not the implementation | Part B |

---

## Hints

- **mcp 2.x renamed things.** `FastMCP` is now `MCPServer`
  (`mcp.server.mcpserver`), and result fields are snake_case (`is_error`,
  `structured_content`). Tutorials written for 1.x will mislead you.
- **Returning `{"error": ...}` is not an error.** To the client, it is a
  successful call whose content mentions an error. Raise `ToolError`.
- **Two clients can disagree about an error.** The Agents SDK checks required
  arguments itself and never sends the call. Your client sends it and gets the
  server's error. Both are errors, and the words are different.
- **The tool list is in every prompt.** It is tokens the model pays for on every
  call. Measure it before you add a tool.

---

## What separates a good report from an adequate one

- An adequate report says every test passes. A good one shows the test **failing
  first**, on the starter and on a deliberately broken server, and says what
  each failure would have cost Lab 17.
- An adequate report says the server works from two clients. A good one shows
  the call-by-call comparison and explains every difference.
- An adequate report lists latencies. A good one says whether MCP's overhead
  matters next to one model call, and what the tool list costs across a
  ten-step agent run.

---

## Questions we will discuss

1. A server says a tool is read-only and it is not. Whose fault is it when an
   agent calls it without asking, and what should a client do about it?
2. Your server exposes the pack to any MCP client. What would you add before
   exposing it over HTTP beyond your laptop?
3. One tool or five: when should two tools become one, and when should one tool
   be split in two?
4. The pack's action writes to a ledger. What changes when it calls a real
   system that can fail halfway?
