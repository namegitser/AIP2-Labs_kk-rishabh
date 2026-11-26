# Lab 16 — start here

Lab 16 arrives as an add-on, `AI-in-Practice-2-Lab16.zip`, with the T9 lecture
notes and the five domain packs in `packs/`. Nothing else to download: MCP and
the Agents SDK are in the course image since week 1
(`python -c "import mcp, agents"` inside the container).

## 0 · Unpack the Lab 16 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab16.zip -d .
git status          # new files only: packs, labs/lab16, theory, decks, a quiz
git add -A && git commit -m "Lab 16 drop" && git push
```

The other two: `git pull`. (Windows/WSL: the Downloads folder is
`/mnt/c/Users/<you>/Downloads`.) If `unzip` asks to replace a file, answer **n**
and tell us: the zip contains no file from an earlier one.

## 1 · Choose your pack, as a team

`packs/README.md` lists the five. Your team keeps its pack for Labs 16, 17 and
18. Tell your instructor which one; at most two teams per pack.

## 2 · Read it

- `packs/<pack>/README.md`: the data, the tools, the rules the tasks hold you to
- `packs/<pack>/tasks_dev.jsonl`: the ten dev tasks and their checks
- `packs/common/grade.py`: what each check type means

## 3 · Solve one task by hand, in Python

Inside the course container:

```bash
python
>>> from packs.insurance import tools as T          # your pack
>>> T.get_claim("CLM-1043272")
>>> T.search_policy("room rent silver plan")[0]["text"]
```

Pick one dev task and answer it with the tools, by hand. Count the calls it took.
This is what Lab 17's agent will have to do alone.

## 4 · Before the lab — checklist

- [ ] Lab 16 zip unpacked and pushed; all three pulled
- [ ] Pack chosen and registered with the instructor
- [ ] Pack README and dev tasks read; one task solved by hand
- [ ] `docker compose exec dev python -c "import mcp, agents; print('ok')"` prints ok
- [ ] Ollama running, with your Lab 14 model (`ollama list`)
- [ ] OVERVIEW read; T9 §2–§3 skimmed
