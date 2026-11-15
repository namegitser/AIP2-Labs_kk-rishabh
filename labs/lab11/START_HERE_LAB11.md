# Lab 11 — start here

Lab 11 arrives as an add-on, `AI-in-Practice-2-Lab11.zip`. Do this before the
lab. It takes about 15 minutes.

## 1 · Unpack the Lab 11 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab11.zip -d .
git status          # new files only: labs/lab11, a quiz, a briefing deck
git add -A && git commit -m "Lab 11 drop" && git push
```

> **It cannot overwrite your work.** The zip contains no file you have edited:
> not `train.py`, `params.yaml`, `app.py`, `dvc.yaml`, `pyproject.toml`, nor
> anything under `reports/`. If `unzip` ever asks to replace a file, answer
> **n** and tell us: that would be a mistake in the drop.

The other two teammates: `git pull`.

## 2 · Your Lab 8 and Lab 9 pipeline must be green

Lab 11 measures **your** Lab 8 model at **your** threshold. Inside the course
container, on every laptop:

```bash
dvc repro                                      # nothing to run, or it finishes
ls artifacts/lab08/operating_point.json        # your Lab 8 Part D output
ls artifacts/bundle/metadata.json              # your Lab 9 bundle
```

If `operating_point.json` is missing, your pipeline does not have Lab 9's
`operating_point` stage yet: see the Lab 9 runsheet, step 0.2.

**Tag the state you start from**, if you have not already: `git tag lab09`
(on the laptop, then `git push --tags`). Part B's troubleshooting relies on it.

## 3 · Two minutes of reading that saves twenty

- `labs/lab11/OVERVIEW.md`
- `labs/lab11/batch_job.sql`. Just look at it. You will read it properly in Part A.
- `theory/T5-notebook-to-production.md` §4.2, on skew

## 4 · Coding agents

Allowed from this lab on, under T6's rules: the spec and tests come first, and
you can **defend every line**. Keep `reports/lab11/agent_log.md`.

## 5 · Before the lab — checklist

- [ ] Lab 11 zip unpacked and pushed; all three have pulled
- [ ] `dvc repro` green on all three laptops; `operating_point.json` exists
- [ ] `lab09` tag exists
- [ ] OVERVIEW read

---

## Troubleshooting

### `unzip` asks to replace a file

Answer **n**, and post the file name on the course channel.

### `dvc repro` fails on `operating_point` or `bundle`

The Lab 9 stages need your Lab 8 `operating_point.py` finished. Finish Lab 8
Part D first.

### `git tag lab09` says the tag exists

Good: it is already there.

**Stuck for more than ten minutes? Post on the course channel** with the exact
command and the full error.
