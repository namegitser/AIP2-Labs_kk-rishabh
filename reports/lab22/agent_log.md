# Lab 22 — Agent log

Coding agent: Claude Code (Claude Opus 5.5), directed by Krishnkant.

- Setup: added `langgraph==1.2.22` as a `graph` dependency group (`pyproject.toml`), `uv lock`
  inside the container (16 added, certifi updated, nothing downgraded; langchain-core 1.9.3 and
  langsmith 0.16.10 are newer than the reference's), `make rebuild`. A Module 1 kit (course zip)
  was used as `$M1`, run inside the course container, not a laptop `.venv`.
- Wrote: `graph_agent.py` TODO 1–6; `decide.py` build_prompt, parse_decision, hybrid_rule and
  `test_parse.py` (7 pass); `improve.py` TODO 1–2.
- **Changed provided code once:** `improve.py` gets `litellm.drop_params = True`. Without it every
  optimiser call to Gemini failed (`UnsupportedParamsError: gemini does not support parameters:
  ['seed']`); the first two Part B runs accepted nothing for that reason and were discarded and rerun.
- Training sets built in the container: hashes `eccbf461ccf7e95e` / `f893116dcdf6b0f3`, as the
  handout. A Kaggle copy of the notebook was made (data from `/kaggle/input`, outputs left in
  `/kaggle/working`); training, template assertion and Modelfile unchanged.
- Base `qwen2.5:3b` scored on local Ollama (port 18010, CPU): 32 min for 120 tickets.
- All other runs on Gemini 3.5 Flash-Lite, total about $1.35 (B ~$0.74, C ~$0.31, D ~$0.28).
- Skeptic's notes: B's acceptance margin (0.002) was below the noise floor (0.006) we measured
  afterwards; C ran 3 runs, not 5; D ran no local arm and no `llm2`.
