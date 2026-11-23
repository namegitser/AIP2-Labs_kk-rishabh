# Lab 15 — start here

Lab 15 arrives as an add-on, `AI-in-Practice-2-Lab15.zip`. Do this at home: the
images need the internet to build, and the lab does not.

## 0 · Unpack the Lab 15 zip — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab15.zip -d .
git status          # new files only: labs/lab15, a quiz, a briefing deck
git add -A && git commit -m "Lab 15 drop" && git push
```

The other two: `git pull`. If `unzip` asks to replace a file, answer **n** and
tell us.

## 1 · Build the images, at home

Inside the course container:

```bash
docker compose -f labs/lab15/compose.airgap.yaml --profile eval build
docker pull nginx:1.29-alpine
docker image ls | grep aip2-aurora          # aip2-aurora:airgap ~650 MB, aip2-aurora:eval
```

## 2 · A Gemini key for grading

Part C grades both stacks with Module 1's Gemini judge, outside the air gap.
Put your Module 1 key in **this** repo's `.env` (git ignores it), then `make up`
so the course container sees it:

```bash
echo "GEMINI_API_KEY=..." >> .env           # on your laptop, in the repo folder
```

No key? You can still do everything except the API arm and the API judge.
Stretch 2 grades with a local judge instead.

## 3 · The models, natively

The stack needs one answering model and one embedding model in Ollama:

```bash
ollama pull nomic-embed-text                 # 274 MB: embeddings
```

and, for `AIRGAP_MAIN` (Lab 14's recommendation, if it fits):

| Laptop | Model | Notes |
|---|---|---|
| Apple Silicon, 16 GB+ | `gemma4:e4b-mlx` (the default) | the reference; 9.5 GB |
| Windows / Linux, 16 GB+ | `gemma4:e4b`, or `llama3.1:8b` | set `AIRGAP_MAIN`, `AIRGAP_SMALL`, `AIRGAP_LARGE` in `.env` |
| 8 GB | `llama3.1:8b` or `granite4` | expect lower correctness; measure it |

**Not a reasoning model** (qwen3.5): Aurora's Module 1 code does not turn
reasoning off, and you met that failure in Lab 14. The reference measured only
Gemma 4 E4B.

To choose, add to `.env` (and `make up`):

```bash
AIRGAP_MAIN=ollama/llama3.1:8b
AIRGAP_SMALL=ollama/llama3.1:8b
AIRGAP_LARGE=ollama/llama3.1:8b
```

**Linux only**: Ollama must listen beyond localhost for containers to reach it
(`OLLAMA_HOST=0.0.0.0`; see Ollama's FAQ).

## 4 · Before the lab — checklist

- [ ] Lab 15 zip unpacked and pushed; all three pulled
- [ ] Both images built; nginx pulled
- [ ] `nomic-embed-text` and your answering model pulled
- [ ] `GEMINI_API_KEY` in `.env` (or a plan without it)
- [ ] OVERVIEW read; `compose.airgap.yaml` read once
