# Lab 22 — Code guide
### What is provided, what is yours

| File | Status | Runs where | What it is |
|---|---|---|---|
| `finetune/make_train_set.py` | provided | laptop, Module 1 `.venv` | Part A: the training set, from Module 1's generator with a new seed |
| `finetune/finetune_colab.ipynb` | provided | Colab, T4 | Part A: QLoRA, the adapter, a Q4_K_M GGUF and its Modelfile |
| `finetune/per_ticket.py` | provided | laptop, Module 1 `.venv` | Part A: runs the unchanged Lab 14 harness and keeps per-ticket results |
| `finetune/holdout_split.py` | provided | anywhere (standard library) | Part A: seen vs unseen templates, from per-ticket results |
| `improve/improve.py` | **yours** (starter) | laptop, Module 1 `.venv` | Part B: the self-improving loop, TODO 1–2 |
| `graph/graph_agent.py` | **yours** (starter) | container | Part C: the Lab 17 agent as a LangGraph graph, TODO 1–6 |
| `graph/run_tasks.py` | provided: **do not weaken it** | container | Part C: Lab 17's runner, imported unchanged, plus `--agent graph` |
| `decide/decide.py` | **provided + yours** | container | Part D: everything except three functions |
| `decide/holdout_scores.parquet` | provided | container | Part D: the Lab 11 model's scores on the 3,796 holdout claims |
| `../lab14/harness.py` | provided, Lab 14 | laptop, Module 1 `.venv` | scores any model on Module 1's test split, unchanged |
| `../lab17/run_tasks.py`, `agent_common.py`, your `agent_loop.py` | Lab 17 | container | the runner, `resolve()`, and your loop, the baseline for Part C |

The section numbers below are the ones the starters' error messages print:
`decide.py` points to §2–§4, `improve.py` to §5.

---

## §1 · `decide.py`: what is provided

```
decide.py sample                                   the fixed sample; the model on it
decide.py run --arm llm|llm2|hybrid|prob           --model ollama/<tag> | gemini/gemini-3.5-flash-lite
          --run N   --subset N   --think   --rpm N   --workers N   --retry-invalid
          --population sample|rest_of_rejected|rest_of_model_approved
decide.py report                                   every arm, in rupees
```

- **The sample** is fixed (`SEED = 20261118`): 300 holdout claims (months 12–13
  only), 100 rejected and 200 approved, each with a weight `w` (6.31 and 15.82)
  so rupees describe the whole holdout. `--subset N` is a fixed stratified draw
  from it (a third rejected), with rescaled weights.
- **`claim_card(row)`** is the claim as the LLM sees it: 20 fields and the
  diagnosis text, nothing in `NEVER_SHOWN` (the label, `approved_amount`,
  `assessor_note_length`, `month_index`, the batch job's `claims_in_last_90d`,
  which counts future claims). It asserts this.
- **`call_llm`**: local models through Ollama's native `/api/chat`, which
  honours `think`; API models through LiteLLM, with its own back-off on rate
  limits (five attempts, 15 s doubling). `think` is not sent to Gemini: LiteLLM
  1.83 refuses `reasoning_effort` for Gemini 3.5 Flash-Lite
  (`UnsupportedParamsError`, measured).
- **`decide_one`** records every call. A failed call (timeout, quota) is an
  **error, not a decision**: `report` leaves it out, and the next `run` retries
  it. A reply your parser cannot read becomes **review**, never approve.
- **`run` resumes.** It skips claims already decided in the same results file
  (`<arm>__<model>__<think>__run<N>.jsonl`), so `--subset 90 --run 1` followed
  by `--run 1` decides the other 210 and no claim twice.
- **`report`** prints, for every arm and run that decided **all 300** claims:
  ₹/claim with a stratified bootstrap 95% CI, the share of resamples cheaper
  than ₹500, automation, recall of rejections, bad claims paid; the same through
  your `hybrid_rule` (GUARDED); latency and tokens; then the flip rate between
  runs (on whatever claims both runs decided), thinking on vs off, calibration
  for `prob`, and the rejected claims each arm approved, with their reasons.

## §2 · `build_prompt(arm, row)`

Return `(system, user)`. Every arm sees `claim_card(row)` and `POLICY_RULES`
(provided, summarised from the insurance pack's current policy documents).

- **Say what each action costs.** The model's threshold encodes Lab 8's cost
  function as a number (0.017); the LLM knows it only if you say it, in words a
  claims manager would recognise: approve and a claim that should have been
  rejected costs its amount; review costs ₹500. The reference wrote it as
  "approve only when P(reject) × amount < ₹500".
- **Ask for exactly one JSON object**: `{"decision": "approve" | "review",
  "reason": "<one sentence>"}`; for `prob`, `{"p_reject": <0..1>, "reason":
  "..."}`.
- **`hybrid`** adds the model's score `row["p_reject"]` and the operating rule.
  Say what the model is and is not good at; do not tell the LLM to obey it, or
  you are measuring the model twice. (The reference's two LLMs, given the same
  hybrid prompt, failed in opposite directions: Gemini approved claims scored up
  to 0.117 and over ₹1 lakh; gemma4 reviewed 300 of 300.)
- **`llm2`** is your second prompt for `llm`, written after reading `llm`'s
  reasons for the rejected claims it approved. Change the prompt, not the
  parser. The reference's: the action space had no "reject", and Gemini read
  "approve" as "skip the assessor" (5 of its 17 bad approvals had a reason
  saying the claim should be rejected). Renaming the actions (`pay_now` /
  `assessor`, "only an assessor can reject") removed that (5 → 1), and
  automation rose from 44% to 63%, bad approvals from 17 to 23: ₹2,117 →
  ₹2,850. And it was fixed on the same sample it is measured on: say so.

## §3 · `parse_decision(text, arm)`

Return `{"decision", "reason", "p_reject"}` or `None`; `None` sends the claim to
review. Never guess an approval from a malformed reply. What replies really
contain:

- a ```` ```json ```` fence; text before or after the object;
- **a stray extra `}`**. The reference's greedy `\{.*\}` regex captured both
  braces of a `}}` and made a complete object unreadable (1 of 4,783 replies).
  Read one object and ignore the rest: `json.JSONDecoder().raw_decode` from the
  first `{`;
- `"Approve"` (case), `"p_reject": "3%"` or `"0.03"` (a string, a percentage);
- nothing at all (a thinking model that ran out of tokens).

For `prob`, check `0 <= p_reject <= 1` and set `decision` by `THRESHOLD`, as the
model does; `report` also tries `p × amount < ₹500`.

Test it before any model call, in `labs/lab22/decide/test_parse.py`. The file
is not a package, so load it by path:

```python
import importlib.util
spec = importlib.util.spec_from_file_location("decide", "labs/lab22/decide/decide.py")
decide = importlib.util.module_from_spec(spec); spec.loader.exec_module(decide)

def test_stray_brace():
    assert decide.parse_decision('{"decision": "review", "reason": "x"}}', "llm")["decision"] == "review"
```

## §4 · `hybrid_rule(p_model, llm_decision)`

The final action when both have a say: `report` applies it to every `llm` and
`hybrid` run, with no extra calls, and prints it as GUARDED. Decide, and write
the rule in the docstring before the code: may the LLM approve a claim the
model sends to review? May it stop one the model would approve? CONCEPTS "A
veto, not a vote" has the options and the reference's measurement. Whatever you
choose, it is one or two lines of code and a paragraph you defend to Aurora's
head of claims.

---

## §5 · `improve.py`: TODO 1 and TODO 2

Run on the laptop, in the Module 1 `.venv`, from the Module 1 repo, like the
Lab 14 harness. It changes nothing in Module 1: the extractor is
`solutions.lab1_extract.extract_c` (or `--extractor labs.lab1.extract`), and
the only thing swapped is the module's `SYSTEM_PROMPT`, which `extract_c` reads
at call time. The schema and its field descriptions are not touched. Scoring is
Module 1's `run_eval` with Module 1's metric, so round 0 is a Lab 14 number.

```
improve.py --model ollama/<tag>  --no-think  --ctx 8192
           --optimiser ollama/<tag>  --opt-no-think  --opt-ctx 16384  --opt-temperature 0.7
           --rounds 5  --show 12  --seed 1  --workers 4
           --mode append|rewrite    --select dev|split    --no-test    --save path.json
```

**Provided** (read them before you write the TODOs): `evaluate()` (one pass of
`run_eval`, and a re-run of any ticket whose blank record came from a timeout or
connection error, so the machine's failures are not scored as the prompt's);
`score()` (field and record, en and hi-en, per field); `failures()` (per ticket:
the text and `[(field, predicted, gold)]` for the fields the prompt controls);
`paired_bootstrap()`; `propose()` (one optimiser call; it takes the **last**
block between `<prompt>` and `</prompt>`); `compose()` (how the edited text is
joined to Module 1's prompt). `MODEL_FIELDS` are the six fields the model
decides (`escalate` is computed from `urgency`; `policy_number` and
`contains_pii` are regex, so no prompt can move them). `RULES` is the
annotation-guidelines section of your Module 1 `data/README.md`.

**TODO 1, `critique_prompt(current, sc, fails, rng)`**: the message to the
optimiser. Decide, and defend in the report:

- **Does it see the annotation rules?** An optimiser that sees only examples
  writes rules about the examples.
- **How many failing tickets, which, and how much of each?** `a.show` of them
  (12 by default), a fresh `rng.sample` each round or the same ones; predicted
  against gold for the wrong fields only. Mind the optimiser's context window.
- **What it cannot change.** The schema, and the fields code computes. The
  reference said so and its optimiser still wrote rules about `escalate` and
  `contains_pii`, and broke its 150-word cap: read what yours writes.
- **General rules, not rules about these tickets.** Ask for them; then measure
  whether asking was enough (dev gain against test gain).
- **The mode.** With `--mode append` (the default) `current` is the list of
  extra rules ("" at round 0): show the fixed base prompt as context and ask for
  the whole new list. With `--mode rewrite` it is the whole prompt.
- **The reply format.** A short diagnosis, then the new text between `<prompt>`
  and `</prompt>`.

**TODO 2, `accept(cand, best)`**: both are `score()` on the **selection**
tickets (all of dev with `--select dev`, the other half with `--select split`).
Which number decides? Is a tie an improvement? A candidate that gains field
accuracy and loses records, or loses Hinglish? A margin, and how big is one
ticket's worth? CONCEPTS "The acceptance rule" has the reference's choice and
what it caught.

Until both are written, the script stops before its first model call with
`TODO 1: the critique prompt -- write it first (CODE_GUIDE).` (or TODO 2's).

**Output.** Per round: dev score, select score against the best, ACCEPT or
reject, prompt length, optimiser and evaluation seconds. At the end, if a round
was accepted: round 0 and the best on test, the paired difference and its 95%
interval, Hinglish separately; calls, tokens and minutes. The JSON keeps every
round's prompt, scores and timings; `.partial` is written after each round.

---

## §6 · `graph_agent.py`: TODO 1–6

Same interface as Lab 17's `agent_loop.py`, so `run_tasks.py` grades it the same
way: `async def run(prompt, pack, model, approve, ledger, max_steps=12) -> dict`.
Provided: the model call (`agent`, Lab 17's TODO 2–3, through `resolve()`) and
the tool execution (`run_tools`, Lab 17's TODO 5, including the denied and
bad-JSON replies). Yours, about 22 logical lines:

| TODO | What | The part that bites |
|---|---|---|
| 1 `needs_human(tool)` | the gate rule, from the server's annotations | anything not promised `read_only_hint=True` needs a human; no annotations counts as "may act". On the course server this picks the same tools as Lab 17's `destructive_hint` rule |
| 2 `after_agent(state)` | END, `"gate"` or `"tools"` | the last message is the model's; any call to a gated tool goes to the gate |
| 3 `gate(state)` | one `interrupt({"tool", "args"})` per gated call; return `{"decisions": {call_id: bool}}` | **it re-runs from the top on resume**: no tool call, no side effect in here |
| 4 `after_tools(state)` | back to `"agent"`, or END when `steps >= max_steps` | this is the step budget: LangGraph has none by default |
| 5 the graph | three nodes, the edges, `compile(checkpointer=InMemorySaver())` | no checkpointer, nothing to pause into |
| 6 run and resume | a fresh `thread_id`; `recursion_limit`; `ainvoke`; while `__interrupt__`: ask `approve()`, resume with `Command(resume=...)` | `recursion_limit` counts super-steps: one model call is 2–3 of them here; the default is 10,007 |

The dependency decision, measured: the graph calls LiteLLM directly with
OpenAI-format dict messages in the state. LangChain chat models are optional in
LangGraph, and the obvious ones did not work here: `langchain-mcp-adapters`
needs mcp 1.x (0.3.2 pins `mcp<2.0.0`; 0.3.1 crashes on import with the course's
mcp 2.2.0); `ChatOpenAI` drops Gemini 3's thought signature (`400 Function call
is missing a thought_signature` on the second tool turn); `langchain-litellm`
0.6.4 works but downgrades `cryptography` for every lab. Do not install them.

**No `from __future__ import annotations` in this file.** `StateGraph(State)`
reads `State`'s type hints at build time; `run_tasks.py` loads the agent with
`importlib` without registering it in `sys.modules`, so string annotations
cannot be resolved: `NameError: name 'Annotated' is not defined`, reported by
the runner only as `ExceptionGroup: unhandled errors in a TaskGroup`.

LangSmith, LangChain's tracer, is installed with LangGraph and is off unless
`LANGSMITH_TRACING=true`; the starter sets it `false` explicitly. (The Agents
SDK's default was the opposite.)

`run_tasks.py` here imports `labs/lab17/run_tasks.py` unchanged: the same tasks,
the same fresh server and ledger per task run, the same grader and summary, so a
difference between `graph` and `loop` is the orchestration and nothing else.
Results go to `labs/lab22/graph/results/`. `--agent loop` and `--agent sdk` run
your Lab 17 agents.

---

## §7 · Part A's tools

**`make_train_set.py`** (laptop, Module 1 `.venv`, from the Module 1 repo; it
only reads):

```
make_train_set.py --out DIR  [--n-train 800 --n-valid 80]  [--seed 20261118]
                  [--holdout-templates 1,5,9,...]  [--format served|chat]  [--extractor solutions.lab1_extract]
```

1. Imports Module 1's `scripts/make_tickets.py` and re-runs its generation loop
   with a different seed (Module 1's is 20260401; the script refuses it).
2. Proves the re-implementation faithful: with Module 1's seed it must reproduce
   `extraction_dev.jsonl` and `extraction_test.jsonl` exactly, or it stops.
3. Captures the request your extractor really sends (the model call intercepted,
   no network), and renders it as the harness's `ollama/` route delivers it
   (`--format served`). `--format chat` is the textbook layout, for
   `ollama_chat/` or OpenAI-style serving only.
4. Drops any candidate that matches a dev, test or blind ticket, verbatim or
   masked. Writes `train.jsonl`, `valid.jsonl` and `manifest.json` (counts, seed,
   SHA-256 prefixes, and the test-ticket → template map `holdout_split.py`
   needs). Deterministic: the same inputs give byte-identical files.

**`finetune_colab.ipynb`**: 13 steps; the ones that matter are 4 (the template
assertion: the rendered training text must start with Qwen's default system line
followed by `### System:`), 6 (training: `max_steps=100`, or 50 for the 400-example
hold-out set; wall time, peak memory, losses), 9 (the GGUF: Unsloth builds
llama.cpp, merges, converts and quantises to `q4_k_m`) and 11 (the Modelfile:
`TEMPLATE` and `SYSTEM` byte-identical to `qwen2.5:3b`'s). Leave the Modelfile
as written.

**`per_ticket.py`**: `PER_TICKET_OUT=<file> python per_ticket.py <harness.py>
<harness arguments>`. It runs the harness itself, unchanged, and also writes one
row per ticket (`id`, `output`, `metrics`, `error`, `latency_ms`); the harness's
own `--save` output is what it would have been.

**`holdout_split.py`**: `holdout_split.py <manifest.json> <run>_tickets.json ...`:
one row per run, seen and unseen field and record, and unseen urgency,
sentiment and category.
