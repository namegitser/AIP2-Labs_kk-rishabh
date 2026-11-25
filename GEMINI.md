# AGENTS.md — how to work in this repository

Copy this file to the repository root **three times**, because each agent looks
for a different name:

```bash
cp labs/lab10/AGENTS.md AGENTS.md        # Codex, and most other agents
cp labs/lab10/AGENTS.md CLAUDE.md        # Claude Code
cp labs/lab10/AGENTS.md GEMINI.md        # Gemini CLI
```

Then edit the "This team" section. Everything below the line is written for the
agent.

---

## This team

- Team: `AIP2-Labs_kk-rishabh` · members: `Rishabh Gupta, Krishnkant`
- Current task: `Lab 14: Go Local — local model benchmark and report`

## The environment — read this first

- **All Python runs inside the course container**, never on the host. Run every
  Python, pytest, dvc or uv command as:
  `docker compose exec dev <command>`, for example
  `docker compose exec dev pytest -q labs/lab10/tests`.
  Inside the container the repository is at `/workspace`.
- **Do not `pip install` anything.** pip is disabled on purpose, and it will
  tell you so. The environment comes from `uv.lock`. To add a dependency: edit
  `pyproject.toml` (the base `dependencies` if a service needs it at run time;
  otherwise a group), run `docker compose exec dev uv lock`, and say so in your
  summary. Never add a package that is not already on PyPI under that exact
  name. Check before you add it.
- **Docker**: `docker build` / `docker run` work from the host or from inside
  the container, and both use the laptop's engine. A container you start is
  reached at `localhost:<port>` from the host and at
  `host.docker.internal:<port>` from inside the course container.
- **Ports**: use 18000–18099 only. Never 8000, 8080 or 5000 on the host.
- **Never stop, remove or modify containers, images or volumes you did not
  create in this task.** Other projects run on this laptop. Name everything
  you create so it is recognisably yours, and remove it when you are done.
- **Every wait needs a deadline.** Never write a loop that polls a service
  without a timeout.

## Rules for changes

- **Tests are the specification.** Make the tests pass by changing the
  implementation. **Never edit, skip, delete or weaken a test** to make it
  pass. If you believe a test is wrong, stop and say why.
- **Do not edit** anything under `data/`, `supplied_model/`,
  `labs/*/client_acceptance/`, or any file named `test_contract*.py`.
- Keep changes inside the folder the task names, plus `pyproject.toml` /
  `uv.lock` if a dependency is genuinely needed.
- No secrets in code or images. No data files in images: data is mounted at
  run time.
- Images run as a non-root user, have a `HEALTHCHECK`, and use an allowlist
  `.dockerignore` (`*` then `!` what is needed).

## When you finish

End with a short summary: files changed, commands run and their results (test
counts), dependencies added, and **anything you were unsure about or could not
verify**. Do not claim a test passed unless you ran it and saw it pass.
