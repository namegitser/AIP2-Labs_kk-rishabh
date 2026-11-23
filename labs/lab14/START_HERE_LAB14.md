# Lab 14 — start here

Lab 14 arrives as an add-on, `AI-in-Practice-2-Lab14.zip`, with the T8 lecture
notes. Do this at home, the evening before: most of it is downloads, and 27
laptops pulling gigabytes on campus Wi-Fi at 2 pm is not a plan.

## 1 · Unpack the Lab 14 zip — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab14.zip -d .
git status          # new files only: labs/lab14, theory, decks, a quiz
git add -A && git commit -m "Lab 14 drop" && git push
```

The other two: `git pull`. (Windows/WSL: the Downloads folder is
`/mnt/c/Users/<you>/Downloads`.) If `unzip` asks to replace a file, answer **n**
and tell us.

## 2 · Install the runtimes, natively (not in Docker)

- **Ollama**: <https://ollama.com/download>. Check: `ollama --version`.
- **LM Studio** (Part D; one teammate is enough): <https://lmstudio.ai>.

A model inside Docker on a Mac cannot reach the GPU (measured: 10× slower).
The runtimes run on your laptop; everything else talks to them.

## 3 · Pull models for YOUR memory

Check your RAM first. The model must fit **with room to spare**: the OS, a
browser and the harness need memory too.

| Your laptop | Pull | Download |
|---|---|---|
| **8 GB** | `ollama pull granite4` · `ollama pull qwen3.5:2b-q4_K_M` · `ollama pull qwen3.5:2b` · `ollama pull qwen3.5:4b` | 2.1 + 1.9 + 2.7 + 3.4 GB |
| **16 GB** | the above, plus `ollama pull qwen3.5:4b-q8_0` · `ollama pull llama3.1:8b` | + 5.3 + 4.9 GB |
| **16 GB, Apple Silicon** | also `ollama pull gemma4:e4b-mlx` (Ollama's MLX engine; the reference's best local model). Tight: close everything else | + 9.5 GB (8.8 GB resident) |
| **16 GB, Windows / Linux** | also `ollama pull gemma4:e4b`, if you have the room. Tight on 16 GB | + 9.6 GB |
| **32 GB+** | also `ollama pull qwen3.5:9b` or `qwen2.5:14b-instruct` | 6.6 / 9 GB |

Between the three of you, cover at least three **different** models and one
quantisation pair: `qwen3.5:4b` (4-bit) + `qwen3.5:4b-q8_0`, or on 8 GB machines
`qwen3.5:2b-q4_K_M` + `qwen3.5:2b` (whose default tag **is** the 8-bit build:
read the tag page, not the name). The 2B pair was not measured in the reference. For LM Studio, download one model in its
Discover tab that you also have in Ollama.

Before the lab, read each model's licence: `ollama show <model> --license | head`.

## 4 · Your Module 1 environment must still work

The harness runs in your Module 1 repo, exactly as in Module 1:

```bash
cd ~/path/to/your-module1-repo
.venv/bin/python labs/lab1/run_eval.py --split dev --variant c --n 3
```

If that fails, fix it now: `pip install -r requirements.txt` in that `.venv`,
as you did in Module 1. If your Lab 1 extractor was never finished, the harness
can use Module 1's reference one (`--extractor solutions.lab1_extract`).

## 5 · Before the lab — checklist

- [ ] Lab 14 zip unpacked and pushed; all three pulled
- [ ] Ollama running; your models pulled; licences read
- [ ] One teammate has LM Studio with one shared model
- [ ] Module 1 environment runs `run_eval.py`
- [ ] Your laptops' specs in `reports/lab14/machine.txt`
- [ ] OVERVIEW read

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ollama pull` stalls | Resume: run the same command again; it continues |
| Disk full | `ollama rm <model>` for anything you do not need; a 14B model is 9 GB |
| Mac: `gemma4:e4b-mlx` not found | Your Ollama is older than 0.34: update it |
| The harness or anything in your Module 1 `.venv` hangs for minutes, then maybe works | Your repo is in an iCloud- or OneDrive-synced folder and the OS has moved files to the cloud to save disk. Measured on the reference Mac: 15,467 files of a `.venv` evicted, every import stalled. Keep repos outside synced folders, and keep 20 GB free |
| `ollama list` shows models ending in `:cloud` | Those run on Ollama's servers, not your laptop. Do not use them in this lab |
