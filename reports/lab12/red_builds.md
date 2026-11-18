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
