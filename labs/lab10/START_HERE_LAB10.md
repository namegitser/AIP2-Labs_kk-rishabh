# Lab 10 — start here

Lab 10 arrives as an add-on, `AI-in-Practice-2-Lab10.zip`, with the T6 lecture
notes. Do this **before the lab**. It takes about 20 minutes, most of it getting
an agent working.

## 0 · Unpack the Lab 10 zip into your team repo — once per team

One teammate, **on the laptop**, in the team repo's folder:

```bash
unzip ~/Downloads/AI-in-Practice-2-Lab10.zip -d .
git status          # new files only: labs/lab10, theory, decks, a quiz
git add -A && git commit -m "Lab 10 drop" && git push
```

On Windows (WSL) the Downloads folder is `/mnt/c/Users/<you>/Downloads`.

> **It cannot overwrite your work.** The zip contains no file from an earlier
> zip. If `unzip` ever asks to replace a file, answer **n** and tell us: that
> would be a mistake in the drop.

The other two teammates: `git pull`.

## 1 · Get a coding agent working on your laptop

At least **two people per team** need a working agent: one to drive, one to
take over. Use whichever you have access to. The course channel announces the
university-provisioned access.

| Agent | Install | Check |
|---|---|---|
| Claude Code | `npm install -g @anthropic-ai/claude-code`, then `claude` and `/login` | `claude --version` |
| Codex CLI | `npm install -g @openai/codex`, then `codex login` | `codex --version` |
| Gemini CLI | `npm install -g @google/gemini-cli`, then `gemini` and sign in | `gemini --version` |
| A chat UI | nothing to install | you paste; you run the commands |

Agents run **on your laptop**, not in the course container. They need Node.js
(`node --version` ≥ 20). On Windows, install and run them **inside WSL**, in
the same Ubuntu terminal where your repo lives.

**Start agents from a plain terminal**, not from inside another agent or an
editor's AI panel. The reference build measured an agent inheriting another
tool's session and failing to authenticate while logged in.

## 2 · Check the agent can reach the course environment

In the repo root, start the agent and ask it, word for word:

> Run `docker compose exec dev python scripts/check_env.py` and tell me the
> last line of its output.

It should report `Environment ready.` If it tries `pip install`, runs Python
on your laptop directly, or cannot run `docker`, fix that now (see
Troubleshooting), not in the lab.

## 3 · Put the repository's rules where the agent will read them

```bash
cp labs/lab10/AGENTS.md AGENTS.md && cp AGENTS.md CLAUDE.md && cp AGENTS.md GEMINI.md
```

Fill in the "This team" section, commit, push.

## 4 · Find your Lab 9 time log

`reports/lab09/timelog.md`. Part A of Lab 10 is compared against it, so know
how long your Lab 9 Part A took by hand.

## 5 · Read

| # | File | When |
|---|---|---|
| 1 | `labs/lab10/OVERVIEW.md` | before |
| 2 | `labs/lab10/README.md` | before |
| 3 | `labs/lab10/BRIEF.md` | before: the client's request |
| 4 | `theory/T6-engineering-with-coding-agents.md` | before |
| 5 | `labs/lab10/RUNSHEET.md`, `CODE_GUIDE.md`, `REVIEW_CHECKLIST.md` | in the lab |

**Do not open `labs/lab10/client_acceptance/` before Part C.** It is the
client's tests; reading them first defeats the exercise, and your report will
show it.

## 6 · Before the lab — checklist

- [ ] Lab 10 zip unpacked and pushed by one teammate; the others have pulled
- [ ] Two teammates with a working agent (§1–2)
- [ ] `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` at the repo root, filled in, pushed
- [ ] Your Lab 9 Part A time, from your time log
- [ ] OVERVIEW, README, BRIEF and T6 read

---

## Troubleshooting

### The agent runs `pip install`
It will be refused: pip is disabled in the container, on purpose. Point it at
`AGENTS.md`. If it is not reading it, check the file name its tool expects (§3).

### The agent runs `python` on the laptop instead of in the container
Same: `AGENTS.md` says `docker compose exec dev ...`. Say it in the prompt too.

### `docker compose exec dev ...` says the service is not running
`make up` first, in the repo root.

### "OAuth access token has expired", yet you are logged in
You started the agent from inside another tool. Use a plain terminal.

### Codex: "model is not supported when using Codex with a ChatGPT account"
Your configured default model is not available on your plan. Pick one that is
with `-m` (the reference used `gpt-5.5`) or in `~/.codex/config.toml`.

### Gemini CLI: "IneligibleTierError … no longer supported for Gemini Code Assist for individuals"
Personal Google sign-in was refused when the reference was built (Sep 2026).
Use a free AI Studio API key instead: set `GEMINI_API_KEY` in your shell, and
select key-based auth for the repo in `.gemini/settings.json`:
`{"security": {"auth": {"selectedType": "gemini-api-key"}}}`. Never commit the key.

**Stuck for more than ten minutes? Post on the course channel.**
