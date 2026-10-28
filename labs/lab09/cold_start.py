#!/usr/bin/env python3
"""Lab 9 -- how long from `docker run` until the service can answer?  PROVIDED.

    python labs/lab09/cold_start.py --image claims:lab09
    python labs/lab09/cold_start.py --image claims:lab09 --runs 3 --wait-healthy

Each run starts a fresh container from the image, publishes it on the laptop at
--port, and polls GET /ready until it returns 200. The clock starts before
`docker run`, so the time includes starting the container, starting Python,
importing the libraries and loading the model -- everything a real restart
costs. Then the container is removed.

Every wait here has a deadline. The first version of this measurement, written
while building the reference solution, polled a port that an unrelated project
was already using, never saw a 200, and waited forever.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

NAME = "aip2-lab09-coldstart"
# From inside the course container, a port published on the laptop is reached
# through host.docker.internal; `localhost` would be the course container itself.
HOST = "host.docker.internal" if os.environ.get("AIP2_IN_CONTAINER") == "1" else "localhost"


def docker(*args: str, check: bool = True) -> str:
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"docker {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout.strip()


def port_is_free(port: int) -> bool:
    try:
        urllib.request.urlopen(f"http://{HOST}:{port}/", timeout=1)
    except urllib.error.HTTPError:
        return False               # something answered: the port is taken
    except (urllib.error.URLError, OSError):
        return True
    return False


def one_run(image: str, port: int, deadline_s: float, wait_healthy: bool) -> dict:
    docker("rm", "-f", NAME, check=False)
    t0 = time.perf_counter()
    docker("run", "-d", "--name", NAME, "-p", f"{port}:8000", image)
    ready_s, body = None, None
    while time.perf_counter() - t0 < deadline_s:
        try:
            with urllib.request.urlopen(f"http://{HOST}:{port}/ready", timeout=1) as r:
                if r.status == 200:
                    ready_s, body = time.perf_counter() - t0, json.load(r)
                    break
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(0.05)
    out = {"ready_s": round(ready_s, 2) if ready_s else None,
           "model_load_ms": (body or {}).get("load_ms")}
    if ready_s is None:
        out["logs"] = docker("logs", "--tail", "15", NAME, check=False)
    if wait_healthy and ready_s is not None:
        while time.perf_counter() - t0 < deadline_s + 60:
            status = docker("inspect", "-f", "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}",
                            NAME, check=False)
            if status in ("healthy", "unhealthy", "none"):
                out["health"] = status
                out["health_s"] = round(time.perf_counter() - t0, 1)
                break
            time.sleep(0.5)
    docker("rm", "-f", NAME, check=False)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--port", type=int, default=18001)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--deadline", type=float, default=60, help="seconds before giving up on /ready")
    ap.add_argument("--wait-healthy", action="store_true",
                    help="also wait for Docker's HEALTHCHECK verdict (takes one --interval)")
    a = ap.parse_args()

    if not port_is_free(a.port):
        sys.exit(f"Something is already answering on port {a.port}. Stop it (docker ps), "
                 f"or pass --port 180xx. Measuring against someone else's service is the "
                 f"classic way to get a number that means nothing.")
    for i in range(1, a.runs + 1):
        r = one_run(a.image, a.port, a.deadline, a.wait_healthy)
        if r["ready_s"] is None:
            print(f"run {i}: NOT READY within {a.deadline:.0f} s. Last log lines:\n{r['logs']}")
            sys.exit(1)
        extra = f"   health: {r['health']} at {r['health_s']} s" if "health" in r else ""
        print(f"run {i}: ready in {r['ready_s']:.2f} s   (model load {r['model_load_ms']} ms){extra}")


if __name__ == "__main__":
    main()
