# Lab 9 — start here

Lab 9 arrives as an add-on, `AI-in-Practice-2-Lab9.zip`. Do this **before the
lab**. It takes about 20 minutes, and most of that is Docker downloading base
images once.

## 0 · Unpack the Lab 9 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab9.zip -d .
git status          # new files only: labs/lab09, a quiz, a briefing deck
git add -A && git commit -m "Lab 9 drop" && git push
```

On Windows (WSL) the Downloads folder is `/mnt/c/Users/<you>/Downloads`.

> **It cannot overwrite your work.** The zip contains no file from the Lab 8
> zip. If `unzip` ever asks to replace a file, answer **n** and tell us: that
> would be a mistake in the drop.

The other two teammates: `git pull`.

## 1 · Lab 8 must be finished and pushed

Lab 9 serves the model you made reproducible on Monday, at the threshold you
chose. You need, in the team repo:

- [ ] `dvc.yaml` with the `train` stage, and `dvc.lock` committed
- [ ] `labs/lab08/operating_point.py` written (Part D)

Every teammate, **on the laptop**: `git pull`. Then inside the container:

```bash
dvc repro            # rebuilds your Lab 8 model if needed (seconds)
```

## 2 · Pre-pull the base images — 10 min, on a good connection

Inside the course container (it drives your laptop's Docker):

```bash
docker pull python:3.12-slim
docker pull python:3.12
docker pull ghcr.io/astral-sh/uv:0.7.15
```

`python:3.12` is the full image the naive Dockerfile uses, and it is large.
**Pull it at home, not on the lab Wi-Fi with 27 other people.**

## 3 · Check the ports

The lab uses **18000** (the development server), **18001** (your service
container) and **18002** (a second container in Part D). On your laptop:

```bash
docker ps --format '{{.Names}}  {{.Ports}}'
```

If anything already uses 18000–18002, stop it or note a free port in the
18xxx range to use instead. `cold_start.py` refuses to measure against a port
that something else answers on.

## 4 · Read, in this order

| # | File | When | What it is |
|---|---|---|---|
| 1 | `labs/lab09/OVERVIEW.md` | before | **start here.** Why this lab exists, how to approach it |
| 2 | `labs/lab09/README.md` | before | the brief: targets, deliverables, rubric |
| 3 | `labs/lab09/CONCEPTS.md` | before | at least "Where `localhost` is" and "422 vs 500" |
| 4 | `theory/T5-notebook-to-production.md` | before | §5–§8 |
| 5 | `labs/lab09/RUNSHEET.md` | **in the lab** | the step-by-step |
| 6 | `labs/lab09/CODE_GUIDE.md` | **in the lab** | what is provided and what is yours |

Also included: `quizzes/lab9_quiz.html`. Open it after the lab.

## 5 · No coding agents in this lab

Lab 9 is built by hand: no Claude Code, Codex, Copilot or ChatGPT for code.
Documentation, search engines and your teammates are fine. **Keep a time log**,
meaning when each part started and when its tests went green. Lab 10 compares
a coding agent against these times, so an honest log is part of the
deliverable.

## 6 · Before the lab — checklist

- [ ] Lab 9 zip unpacked and pushed by one teammate
- [ ] `git pull` and `dvc repro` done on all three laptops
- [ ] The three base images pulled
- [ ] Ports 18000–18002 free (or alternatives noted)
- [ ] `OVERVIEW.md` read; CONCEPTS "Where `localhost` is" read

---

## Troubleshooting

### `docker: permission denied ... docker.sock` inside the container

Native Linux only: your host's `docker` group id was not passed through. On the
laptop: `make down && make up`. `START_HERE.md` has the Linux notes.

### `docker pull` is very slow or times out

It is the full `python:3.12` image. Retry on a better connection. The lab
cannot start the naive build without it.

### `dvc repro` says `operating_point.json` or `bundle` is missing

You are ahead of the runsheet: those stages are added in Lab 9 Part 0. Only
`train` is expected before the lab.

**Stuck for more than ten minutes? Post on the course channel** with the exact
command and the full error.
