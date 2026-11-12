# Reviewing a diff you did not write

Work through this for every agent change before it is committed. Record each
finding in `reports/lab10/defects.md`: what, where, severity, **found by**
(review, our tests, client acceptance, or the agent itself).

Start with `git diff --stat`, then read every hunk. Do not review the agent's
*summary*. Review the *diff*.

## 1 · Did it change what it was told not to?
- [ ] Any test file changed? `git diff --stat -- '*test*'`. A test changed by
      the implementer is a test that no longer tests anything
- [ ] Files outside the task's folder? Each one needs a reason you can state
- [ ] `pyproject.toml` / `uv.lock` changed? Is every added package real, needed,
      pinned, and in the right group (base = serving; a group = everything else)?

## 2 · Does it do what the spec says, not what the tests happen to check?
- [ ] Every endpoint in the spec exists, with the spec's status codes
- [ ] Edge cases the tests do not cover: boundaries, empty results, ordering
- [ ] Defaults: what happens when an optional parameter is missing?
- [ ] Hard-coded values that should come from configuration or data

## 3 · What could leak or break?
- [ ] Response fields: exactly the agreed set? Any `to_dict()` / `**row` that
      returns every column of a data frame?
- [ ] Error messages that echo internals (paths, stack traces, SQL)
- [ ] Anything built from user input: file paths, SQL, shell commands
- [ ] Secrets, tokens, data files in the image or in git
- [ ] Every wait has a deadline; every external call has a timeout

## 4 · Will it run somewhere else?
- [ ] Imports in the service that are not in the **base** dependencies (the
      course container has every group; the image does not)
- [ ] Paths: relative to the repo root found by `pyproject.toml`, or configured
- [ ] The image: non-root, health check, allowlist ignore file, no data inside

## 5 · Is it the simplest thing that works?
- [ ] Dead code, unused imports, speculative options
- [ ] Per-request work that belongs at startup (loading files, building indexes)
- [ ] Could a reader who has not seen the prompt understand it?

## 6 · Did it tell the truth?
- [ ] Every "tests pass" claim in the agent's summary: rerun it yourself
- [ ] Anything the agent said it verified that it could not have verified
- [ ] **One thing it got confidently wrong.** There is almost always one
