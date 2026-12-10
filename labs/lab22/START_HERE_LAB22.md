# Lab 22 — start here

Lab 22 arrives as an add-on, `AI-in-Practice-2-Lab22.zip`, with the T11 lecture
notes. It needs your Lab 14 harness, your Lab 16 server and your Lab 17 agent,
all working, and three things from home the evening before: a container
rebuild, a 1.9 GB model, and a Google account that gets a GPU.

## 0 · Unpack the Lab 22 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab22.zip -d .
git status          # new files only: labs/lab22, the T11 notes and decks, a quiz, a briefing deck, an infographic
git add -A && git commit -m "Lab 22 drop" && git push
```

The other two: `git pull`. (Windows/WSL: the Downloads folder is
`/mnt/c/Users/<you>/Downloads`.) If `unzip` asks to replace a file, answer **n**
and tell us: the zip contains no file from an earlier one. In particular it
does **not** contain `pyproject.toml` or `uv.lock`: yours carry your own Lab 13
changes, so the next step is two edits by hand.

## 1 · Add LangGraph to your environment, by hand — once per team

Part C needs one new package, `langgraph==1.2.22`, in the course container. The
reference put it in its own dependency group, the way Labs 16–18's `agents`
group is, so a service image never installs it. Make the same two edits in
**your** `pyproject.toml`:

```toml
[dependency-groups]
# ... your existing groups, unchanged ...
agents = ["mcp==2.2.0", "openai-agents[litellm]==0.22.3"]
graph = ["langgraph==1.2.22"]                       # Lab 22 Part C

[tool.uv]
package = false
default-groups = ["train", "versioning", "dev", "agents", "graph"]   # "graph" added
```

Then the lock, **inside the container**, from `/workspace`:

```bash
uv lock                       # rewrites uv.lock only
git diff --stat uv.lock
```

> **Checkpoint.** The reference's lock diff: **15 packages added, 1 updated,
> nothing removed or downgraded**. Added: langgraph 1.2.22,
> langgraph-checkpoint 4.3.2, langgraph-prebuilt 1.1.2, langgraph-sdk 0.4.14,
> langchain-core 1.8.2, langchain-protocol 0.0.21, langsmith 0.15.0 and eight
> small transitive packages. Updated: certifi 2026.7.22 → 2026.10.23
> (langchain-core needs it). If your diff downgrades anything (cryptography,
> mcp, litellm, openai-agents), something else was added: undo it and ask.

Then the image, **on the laptop** (it takes a while: do it at home):

```bash
make rebuild
docker compose exec dev python -c "import importlib.metadata as m; print(m.version('langgraph'))"   # 1.2.22
git add pyproject.toml uv.lock && git commit -m "Lab 22: langgraph" && git push
```

The other two: `git pull`, then `make rebuild` on their own laptops. Then check
nothing from Lab 17 moved:

```bash
python labs/lab17/run_tasks.py --pack <yours> --agent loop --model <your local model> --task <an action task> --runs 1 | tail -3
```

**Do not install** `langchain-mcp-adapters`, `langchain-openai` or
`langchain-litellm` for this lab. Each was tried and measured: the first needs
mcp 1.x (the course has 2.2.0), the second breaks Gemini 3 on the second tool
turn, the third downgrades `cryptography` for every lab.

## 2 · Models, natively in Ollama

| Who | Pull | Download | For |
|---|---|---|---|
| teammate 1 (Parts A, B) | `ollama pull qwen2.5:3b` | 1.9 GB | the base model, and the fine-tune's twin |
| teammate 1 | `granite4` and, on 32 GB+, `qwen3.5:9b` (Lab 14); on 8 or 16 GB, granite4 plays both roles (RUNSHEET 2.2) | 2.1 / 6.6 GB | Part B's extractor and optimiser |
| teammates 2, 3 (Parts C, D) | your Lab 17 model (`gemma4:e4b-mlx`, `gemma4:e4b` or `llama3.1:8b`) | already there | the agent, the decision |

```bash
ollama show qwen2.5:3b --license | head -5
```

**Read it.** Qwen2.5-3B is under the **Qwen Research Licence**, not Apache 2.0
(the 14B you met in Lab 14 is Apache 2.0: in this family, the size decides).
Non-commercial use is fine for coursework. A fine-tuned derivative is still
bound by it, even though the GGUF you build carries no licence text. For a
partner's product it matters: the same recipe would need a base whose licence
allows commercial use. Write one sentence on this in your report.

## 3 · Build both training sets — teammate 1, at home (seconds)

On the laptop, in your **Module 1** repo, with its `.venv` (as for the Lab 14
harness):

```bash
cd ~/path/to/your-module1-repo
AIP2=~/path/to/your-aip2-team-repo
.venv/bin/python $AIP2/labs/lab22/finetune/make_train_set.py \
    --out $AIP2/reports/lab22/train_set
.venv/bin/python $AIP2/labs/lab22/finetune/make_train_set.py --n-train 400 --n-valid 40 \
    --holdout-templates 1,5,9,13,17,21,25,29 --out $AIP2/reports/lab22/train_set_holdout
```

> **Checkpoint.** `faithful: Module 1's seed reproduces extraction_dev.jsonl and
> extraction_test.jsonl exactly`, then the manifest: 800 train, 80 valid, 2,640
> candidates generated, 29 dropped as the same as an evaluation ticket once
> masked, 0 kept. The reference took 3.3 s. With Module 1's `aip` and
> `solutions.lab1_extract` unchanged, `sha256_16` should read
> `eccbf461ccf7e95e` (train) and `f893116dcdf6b0f3` (valid); a different hash
> means your extractor's prompt differs, which is fine, and is the prompt you
> will be scored with.

Read the note it prints at the end. It is Part A's lesson in one paragraph.

**The hold-out set goes to a second teammate.** Whoever runs the hold-out
notebook in their own Google account needs `train.jsonl` and `valid.jsonl` from
`reports/lab22/train_set_holdout/`. Send them by a shared drive, a USB stick or
AirDrop, not git: training files are never committed (the manifest's hashes
record which set you used).

**No `solutions/lab1_extract.py` in your Module 1 repo?** It is Module 1's
reference Lab 1 extractor, which every `--extractor solutions.lab1_extract`
command here uses. It is in the Lab 22 add-on zip; or use your own with
`--extractor labs.lab1.extract` and say so (your hashes will then differ).

## 4 · A Google account with Colab and a T4 — everyone who will train

- Open <https://colab.research.google.com>, File → Upload notebook →
  `labs/lab22/finetune/finetune_colab.ipynb`.
- Runtime → Change runtime type → **T4 GPU**; run step 1 only. It should name
  a T4. Then Runtime → Disconnect and delete runtime.
- A free GPU is not guaranteed at every hour. Check the evening before, and
  have a second account ready: the hold-out run needs one anyway.

**Where your data goes.** Colab is Google's computer. What you upload is stored
and processed on Google's machines, under Google's terms, in a data centre you
do not choose. Today that is acceptable because the tickets are synthetic. With
a partner's real customer data it would not be: the reason to run a model
locally (T8, Lab 15) is that the data must not leave, and training on it in
Colab sends exactly that data to a third party. The alternative is training on
premises. The reference did it on one laptop (Apple M4 Max, mlx-lm): 99
minutes, about 7.6 GB, nothing sent anywhere.

**Colab's training time was not measured.** The reference never ran the notebook
on a T4. That is why it starts first in the lab.

## 5 · Your earlier labs, working

**The Lab 14 harness**, on the laptop, in your Module 1 repo:

```bash
.venv/bin/python $AIP2/labs/lab14/harness.py --model ollama/qwen2.5:3b --ctx 8192 \
    --extractor solutions.lab1_extract --n 3
```

**The Lab 16 server and the Lab 17 agent**, inside the container: section 1's
last command passes one action task.

**Part D's data**, inside the container:

```bash
python labs/lab22/decide/decide.py sample
```

It should report 300 claims, 100 rejected. `expected 3,796 holdout claims with
scores` means `data/claims/claims.parquet` is missing or changed: Part D needs
the course's file, the one every lab since Lab 8 has used.

## 6 · Before the lab — checklist

- [ ] Lab 22 zip unpacked and pushed; all three pulled
- [ ] `pyproject.toml` and `uv.lock` edited, committed, and `make rebuild` done on all three laptops; `langgraph` 1.2.22 in the container
- [ ] Lab 17's loop still passes one action task after the rebuild
- [ ] `qwen2.5:3b` pulled; its licence read
- [ ] Both training sets built; the manifest's numbers checked
- [ ] Two Google accounts that get a T4; the notebook's step 1 run once
- [ ] The Lab 14 harness runs on `qwen2.5:3b`; `decide.py sample` works
- [ ] Tracks agreed (README, "Who does what"); OVERVIEW read; T11 skimmed

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `uv lock` fails in the container | Run it from `/workspace`. It rewrites only `uv.lock`; the environment in `/opt/venv` changes only when you `make rebuild` |
| After `make rebuild`, `import langgraph` fails | The container was not recreated: `make rebuild` does both `build` and `up -d`; check `docker compose ps`, then `make up` |
| `uv lock` downgrades `cryptography` | `langchain-litellm` is in your `pyproject.toml`: remove it |
| `make_train_set.py`: `is not a Module 1 repo` | Run it from your Module 1 repo, or pass `--module1` |
| `make_train_set.py`: `re-implementation does not reproduce extraction_dev.jsonl` | Your Module 1 `scripts/make_tickets.py` or `data/eval/` differs from the course's. Restore them from Module 1's repo; tell us if they are unchanged |
| `ollama create` from safetensors: `unsupported MLX architecture: model "Qwen2ForCausalLM"`, or `unsupported --quantize "q4_K_M"` | Ollama 0.40 imports safetensors through its MLX engine, which does not support Qwen2. Use the notebook's GGUF (`FROM ./<file>.gguf`) |
| `ollama create` on a GGUF: `create-time quantization is only supported for safetensors imports` | The GGUF is already Q4_K_M: no `--quantize` |
| Trying the fine-tune on a Mac with mlx-lm instead of Colab | It works (the reference did), but `iters` counts **micro-batches**, not optimizer steps: batch 1 × 8 accumulation needs `iters: 800` for 100 steps. And batch 4 × 2 took an 18 GB footprint on the reference; 1 × 8 took 7.6 GB. Then `mlx_lm fuse --export-gguf` fails for qwen2 (`Model type qwen2 not supported for GGUF conversion`): convert with llama.cpp's `convert_hf_to_gguf.py` and `llama-quantize … Q4_K_M` |
| The fine-tune scores far below the notebook's smoke test | The prompt the model sees differs from training: served through `ollama_chat/` (it keeps the messages, so the layout differs) or a Modelfile edited. LiteLLM's `ollama/` route flattens the messages into `### System:` / `### User:`; that is what the training set holds. Keep the prompt identical between training and serving |
| `graph_agent.py`: every task CRASH, `ExceptionGroup` | `from __future__ import annotations` in the agent: remove it (CODE_GUIDE §6) |
| Gemini: `RateLimitError`, or runs crawling | Free tier: `--rpm 8` for `run_tasks.py` and `decide.py`. Part C and Part D share one key's quota if both use it at once: one at a time |
| Gemini: `UnsupportedParamsError` mentioning `reasoning_effort` | LiteLLM 1.83 refuses it for Gemini 3.5 Flash-Lite. `decide.py` does not send it; do not add it |
| A harness or `improve.py` run stalls with nothing loaded | Ollama cannot unload another model that a client keeps busy. `ollama ps`; stop the other job. The reference saw a request wait about 10 minutes this way |
| The harness or anything in your Module 1 `.venv` hangs for minutes | The repo is in an iCloud- or OneDrive-synced folder and the OS evicted files (Lab 14). Keep repos outside synced folders, and 20 GB free: the GGUF is 1.9 GB |
