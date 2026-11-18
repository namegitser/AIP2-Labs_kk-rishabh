# Lab 13 — start here

Lab 13 arrives as an add-on, `AI-in-Practice-2-Lab13.zip`.

## 0 · Unpack the Lab 13 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab13.zip -d .
git status          # new files only: labs/lab13, a quiz, a briefing deck
git add -A && git commit -m "Lab 13 drop" && git push
```

The other two teammates: `git pull`, and on the **production laptop** too. If
`unzip` ever asks to replace a file, answer **n** and tell us.

## 1 · Lab 12 must be finished

Lab 13 ships through your Lab 12 pipeline and runs on the same production
laptop:

- [ ] `main` is green and tagged `lab12`
- [ ] `python labs/lab12/deploy.py status` shows a stable release
- [ ] the runner is still registered (GitHub → Settings → Actions → Runners)

## 2 · The observability images, on the production laptop

If you did not pull them for Lab 12 (`START_HERE_LAB12.md` step 4), do it at
home. On campus Wi-Fi, 27 people pulling 2 GB each at once is a bad afternoon.

```bash
docker pull prom/prometheus:v3.14.0          # 350 MB
docker pull jaegertracing/jaeger:2.21.0      # 160 MB
docker pull grafana/grafana:13.2.2           # 1.8 GB -- optional
```

**Short on disk?** Skip Grafana. `observe.py up --no-grafana` still gives you
Prometheus (graphs) and Jaeger (traces). You will build the dashboard's queries
by hand, which is not a bad way to learn them
([`docs/toolkit/yaml-and-github-actions.md`](../../docs/toolkit/yaml-and-github-actions.md), PromQL section).

## 3 · Two minutes of reading that saves twenty

- `labs/lab13/OVERVIEW.md`
- `labs/lab13/telemetry.py`: the whole file is 90 lines
- `theory/T7-delivery-and-operations.md` §3 and §5

## 4 · Before the lab — checklist

- [ ] Lab 13 zip unpacked and pushed; the production laptop has pulled
- [ ] Lab 12 finished, as above
- [ ] Images pulled on the production laptop; at least 4 GB free
- [ ] OVERVIEW read
