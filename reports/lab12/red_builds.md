# Lab 12 Part B: The Four Red Builds

Each CI stage exists to catch a specific type of regression before bad code or bad models reach production. This document records each deliberate regression, the stage that tripped, the error message, and the turnaround time from push to red.

---

## Red 1: `lint`

* **What was changed:** Added an unused import (`import math  # Deliberate unused import for Lab 12 Red 1 (lint)`) at line 26 of `labs/lab11/app.py`.
* **Stage that went red:** `lint`
* **Error message:**
  ```text
  F401 [*] `math` imported but unused
    --> labs/lab11/app.py:26:8
     |
  24 | """
  25 | import datetime as dt
  26 | import math  # Deliberate unused import for Lab 12 Red 1 (lint)
     |        ^^^^
  27 | import json
  28 | import os
     |
  help: Remove unused import: `math`

  Found 1 error.
  ```
* **Push → Red time:** **21 seconds** (Push: 18:40:18Z, Job Started: 18:40:23Z, Job Failed: 18:40:39Z; Reference: 18 s).
* **Downstream impact:** `reproduce`, `test`, `eval-gate`, `image`, and `deploy` were skipped immediately, saving time, compute, and preventing useless model retraining.
* **Resolution:** Reverted cleanly via `git revert --no-edit 6f6565b`.

---

## Red 2: `reproduce`

* **What was changed:** Changed hyperparameter `learning_rate: 0.08` to `0.09` in `labs/lab08/params.yaml` and committed **without** running `dvc repro`.
* **Stage that went red:** `reproduce`
* **Error message:**
  ```text
  committed  f923f55e2a0d693b31f01d1976b69d19abcdd4ed3113f99bf8cefaf895d46c64
  built      ...
  DIFFERENT: the committed metrics describe a model this commit does not build.
  Run `dvc repro` and commit dvc.lock and metrics.json with the change.
  ```
* **Push → Red time:** **49 seconds** for the `reproduce` job (Job Started: 18:51:35Z, Job Failed: 18:52:24Z; Reference: 49 s).
* **Downstream impact:** `test`, `eval-gate`, `image`, and `deploy` were skipped. CI refused to accept unbuilt/untracked model artifacts or code-model mismatch.
* **Resolution:** Reverted cleanly via `git revert --no-edit 691178b`.

---
