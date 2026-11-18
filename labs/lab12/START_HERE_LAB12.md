# Lab 12 — start here

Lab 12 arrives as an add-on, `AI-in-Practice-2-Lab12.zip`, with the T7 lecture
notes. Do this before the lab. It takes about 20 minutes, most of it one download.

## 1 · Unpack the Lab 12 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab12.zip -d .
git status          # new files only: labs/lab12, theory, decks, a quiz
git add -A && git commit -m "Lab 12 drop" && git push
```

> **It cannot overwrite your work.** The zip contains no file you have edited.
> If `unzip` ever asks to replace a file, answer **n** and tell us.
> On Windows (WSL) the Downloads folder is `/mnt/c/Users/<you>/Downloads`.

The other two teammates: `git pull`.

## 2 · Your team repo must be private

Lab 12 runs a GitHub Actions runner **on one of your laptops**. A runner on a
public repository runs code from any stranger's pull request. GitHub → the repo
→ **Settings → General → Danger zone → Change visibility** → Private, if it is
not already. If the course organisation owns the repo and you cannot change
this, tell us before the lab.

## 3 · Choose the production laptop, and download the runner there

One laptop hosts "production" for Labs 12 and 13: the runner, the registry, the
service. Choose the one that is most often on, with the most free disk (at least
6 GB for both labs). Then, **inside its course container**:

```bash
bash labs/lab12/runner.sh install        # ~140 MB (Apple Silicon) or ~230 MB (Intel/AMD); sha256-checked
```

It installs into your container home folder, which survives `make down`.

## 4 · Images for Labs 12 and 13 (on the production laptop, at home)

```bash
docker pull prom/prometheus:v3.14.0
docker pull jaegertracing/jaeger:2.21.0
docker pull grafana/grafana:13.2.2        # 1.8 GB; skip it if disk is tight (Lab 13 works without)
docker pull nginx:1.29-alpine && docker pull registry:3   # Lab 12 needs these two: the router and the registry
```

## 5 · Two minutes of reading that saves twenty

- `labs/lab12/OVERVIEW.md`
- `labs/lab12/deploy.py`: the docstring and `cmd_release()`
- `theory/T7-delivery-and-operations.md` §1–§2

## 6 · Before the lab — checklist

- [ ] Lab 12 zip unpacked and pushed; all three have pulled
- [ ] The team repo is **private**
- [ ] Production laptop chosen; `runner.sh install` done there
- [ ] Images pulled on the production laptop
- [ ] `dvc repro` runs nothing and `labs/lab11/test_no_skew.py` passes on the production laptop
- [ ] OVERVIEW read

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `runner.sh install`: `sha256sum: WARNING: 1 computed checksum did NOT match` | The download was corrupted or is not GitHub's. Delete `~/actions-runner/*.tar.gz` and retry. Never skip the check |
| `runner.sh`: "Run this INSIDE the course container" | `make shell` first |
| The download stalls at 0% for a minute | It did for the reference too (75 s), then ran at 12 MB/s. Wait |
| `Libicu's dependencies is missing` | Your course image predates Lab 12's: `make rebuild` (it adds `libicu76`) |
