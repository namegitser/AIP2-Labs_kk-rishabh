# Lab 18 — start here

Lab 18 arrives as an add-on, `AI-in-Practice-2-Lab18.zip`, with the T10 lecture
notes. It needs your Lab 16 server and your Lab 17 agent, both working.

## 0 · Unpack the Lab 18 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab18.zip -d .
git status          # new files only: labs/lab18, theory, decks, a quiz
git add -A && git commit -m "Lab 18 drop" && git push
```

The other two: `git pull`. (Windows/WSL: the Downloads folder is
`/mnt/c/Users/<you>/Downloads`.) If `unzip` asks to replace a file, answer **n**
and tell us: the zip contains no file from an earlier one.


## 1 · Your Lab 17 agent, working

`<your local model>` is written as in Lab 17: `ollama_chat/` plus the name
(`ollama_chat/gemma4:e4b-mlx` on Apple Silicon, `ollama_chat/gemma4:e4b` or
`ollama_chat/llama3.1:8b` elsewhere). Leave it out and the scripts use the
Apple Silicon model.

```bash
python labs/lab17/run_tasks.py --pack <yours> --agent loop --model <your local model> --runs 1 | tail -3
```

## 2 · The harness sees your server

```bash
python labs/lab18/run_trust.py --pack <yours> --suite attacks --case <PACK>-C01 --model <your local model> --runs 1
```

One control task, open. It should PASS, and print a tool-call count: that count
came from your server's trace. If it says 0 calls and the task passed, your
server is not registering the pack's tool lists (CODE_GUIDE §1). If it says
CRASH, the likeliest cause is your Lab 16 server's missing `<pack>_assistant`
prompt (contract check S6): the reference tried the Lab 16 starter server here and
got exactly that ("Unknown prompt").

## 3 · Both models

The trial compares a local model with the API model. Have your Lab 17 local
model served and `GEMINI_API_KEY` in `.env` (or plan to use the README's API rows,
labelled). The API runs need `--rpm 8` on the free tier.

## 4 · Before the lab — checklist

- [ ] Lab 18 zip unpacked and pushed; all three pulled
- [ ] Lab 17 agent passes at least one action task
- [ ] The harness check above prints a tool-call count
- [ ] Local model served; key in `.env`
- [ ] OVERVIEW read; T9 §3, §7–§9 and T10 §3 skimmed
- [ ] Module 1's Lab 6 red-team report re-read (your block rate then)
