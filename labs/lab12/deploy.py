#!/usr/bin/env python3
"""Lab 12 -- deploy the claims service to "production" on this laptop.  PROVIDED.

    python labs/lab12/deploy.py up                      # registry + router, once
    python labs/lab12/deploy.py history                 # claims history -> prod volume
    python labs/lab12/deploy.py release IMAGE           # canary, check, promote or roll back
    python labs/lab12/deploy.py rollback                # back to the previous version
    python labs/lab12/deploy.py trial IMAGE --runs 5    # measure a canary; change nothing
    python labs/lab12/deploy.py status
    python labs/lab12/deploy.py down                    # remove all of it

"Production" here is a small stack on your laptop, all names starting aip2-prod:

    you / CI ──► aip2-prod-router (nginx, :18080) ──► stable    (e.g. 80%)
                                                  ├─► baseline  (e.g. 10%)  old version, fresh
                                                  └─► canary    (e.g. 10%)  new version
    aip2-prod-registry (:18050)    images, by git commit
    aip2-prod-history  (volume)    the claims history, read-only in every container
    aip2-prod-state    (volume)    which container is stable / canary / previous

When the course VM arrives, the same script runs there unchanged: nothing in it
knows it is on a laptop. Everything goes through the Docker CLI, so it works the
same from the course container, from a CI runner, and from any OS.

How a release goes (read `cmd_release()` below -- it is the lab):
  1. start the candidate AND a fresh copy of the current version (the baseline);
     wait until Docker says both are healthy
  2. route --canary percent of traffic to each (nginx split_clients)
  3. run the canary check: real claims through the router, then judge the pools
  4. pass -> 100% to the candidate, the old version is STOPPED, not deleted
     fail -> 0% to the candidate, candidate removed, exit code 1
The stopped old version is what makes `rollback` take seconds instead of a rebuild.

Why a baseline and not just "canary vs stable": measured in the reference run,
with the SAME image in both pools, the canary's p95 was about half of stable's.
At 10% of the traffic it simply queues less. Compare the new version with the
old one under the same load and age -- a baseline -- or a slow canary looks fast.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
NET = "aip2-prod"
ROUTER, REGISTRY, BASELINE = "aip2-prod-router", "aip2-prod-registry", "aip2-prod-baseline"
HISTORY_VOL, STATE_VOL = "aip2-prod-history", "aip2-prod-state"
PREDICTIONS_VOL = "aip2-prod-predictions"                        # Lab 13
PROMETHEUS, JAEGER = "aip2-prod-prometheus", "aip2-prod-jaeger"   # Lab 13 (labs/lab13/observe.py)
ROUTER_PORT, REGISTRY_PORT = 18080, 18050
ROUTER_IMAGE, REGISTRY_IMAGE = "nginx:1.29-alpine", "registry:3"
# From inside the course container (or a CI job running in it), the router is on
# the HOST. `localhost` in here is the container itself.
ROUTER_URL = f"http://host.docker.internal:{ROUTER_PORT}"
READY_DEADLINE_S = 60          # every wait has a deadline (Lab 11: one without hung 6 min)


# ── small helpers ───────────────────────────────────────────────────────────────
def sh(*args: str, check: bool = True, capture: bool = True, stdin: str | None = None) -> str:
    r = subprocess.run(args, input=stdin, text=True, capture_output=capture)
    if check and r.returncode != 0:
        raise SystemExit(f"$ {' '.join(args)}\n{(r.stderr or r.stdout or '').strip()}")
    return (r.stdout or "").strip()


def exists(kind: str, name: str) -> bool:
    return subprocess.run(["docker", kind, "inspect", name], capture_output=True).returncode == 0


def say(msg: str) -> None:
    print(f"[deploy {time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ── state: kept in a volume on the router, so every checkout sees the same truth ──
def load_state() -> dict:
    raw = sh("docker", "exec", ROUTER, "cat", "/state/deploy.json", check=False)
    return json.loads(raw) if raw else {"stable": None, "canary": None, "previous": None, "log": []}


def save_state(state: dict) -> None:
    sh("docker", "exec", "-i", ROUTER, "sh", "-c", "cat > /state/deploy.json",
       stdin=json.dumps(state, indent=2))


def log(state: dict, event: str, **kw) -> None:
    state["log"].append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         "event": event, **kw})


# ── the router ──────────────────────────────────────────────────────────────────
def nginx_conf(stable: str, canary: str | None, percent: int, baseline: str | None) -> str:
    """Upstream pools and a random split. X-Pool tells the caller who answered."""
    upstreams = f"upstream stable {{ server {stable}:8000; }}\n"
    if canary and baseline and percent > 0:
        upstreams += (f"upstream canary {{ server {canary}:8000; }}\n"
                      f"upstream baseline {{ server {baseline}:8000; }}\n")
        split = (f'split_clients "${{request_id}}" $pool '
                 f'{{ {percent}% canary; {percent}% baseline; * stable; }}\n')
    else:
        split = 'map "" $pool { default stable; }\n'
    return upstreams + split + """
log_format pools '$time_iso8601 $pool $status $request_time $request_uri';
server {
    listen 80;
    access_log /var/log/nginx/access.log pools;
    location / {
        proxy_pass http://$pool;
        proxy_set_header Host $host;
        add_header X-Pool $pool always;
    }
}
"""


def route(stable: str, canary: str | None = None, percent: int = 0, baseline: str | None = None) -> None:
    """Write the router config, test it, reload gracefully. In-flight requests finish."""
    sh("docker", "exec", "-i", ROUTER, "sh", "-c", "cat > /etc/nginx/conf.d/default.conf",
       stdin=nginx_conf(stable, canary, percent, baseline))
    sh("docker", "exec", ROUTER, "nginx", "-t")
    sh("docker", "exec", ROUTER, "nginx", "-s", "reload")
    time.sleep(0.5)            # workers pick up the new config
    if canary and percent:
        say(f"router: {100 - 2 * percent}% {stable}, {percent}% {baseline} (baseline), {percent}% {canary}")
    else:
        say(f"router: 100% {stable}")


# ── service containers ──────────────────────────────────────────────────────────
def container_name(image: str) -> str:
    """aip2-prod-<tag>: one container per image tag (the tag is the git commit)."""
    return "aip2-prod-" + image.rsplit(":", 1)[-1][:12]


def start(image: str, name: str | None = None) -> str:
    name = name or container_name(image)
    if exists("container", name):
        sh("docker", "rm", "-f", name)
    sh("docker", "run", "-d", "--name", name, "--network", NET, "--restart", "unless-stopped",
       "-v", f"{HISTORY_VOL}:/data:ro",
       # Lab 13: where the service writes its prediction log, and where it sends
       # telemetry. An image that does neither simply ignores both.
       "-v", f"{PREDICTIONS_VOL}:/predictions",
       "-e", f"OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://{PROMETHEUS}:9090/api/v1/otlp/v1/metrics",
       "-e", f"OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://{JAEGER}:4318/v1/traces",
       "-e", "OTEL_SERVICE_NAME=claims-triage", "-e", f"OTEL_RESOURCE_ATTRIBUTES=service.instance.id={name}",
       "--label", "aip2.prod=1", image)
    return name


def wait_healthy(name: str) -> float:
    """Poll Docker's HEALTHCHECK status (the image's own /ready probe). Deadline enforced."""
    if sh("docker", "inspect", "-f", "{{if .Config.Healthcheck}}yes{{end}}", name) != "yes":
        raise SystemExit(f"{name}: the image has no HEALTHCHECK (Lab 9), so nothing can say "
                         "when it is ready. Add one to the Dockerfile.")
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < READY_DEADLINE_S:
        status = sh("docker", "inspect", "-f", "{{.State.Health.Status}}", name, check=False)
        if status == "healthy":
            return time.perf_counter() - t0
        if sh("docker", "inspect", "-f", "{{.State.Running}}", name, check=False) != "true":
            break
        time.sleep(0.25)
    logs = sh("docker", "logs", "--tail", "15", name, check=False)
    raise SystemExit(f"{name} never became healthy within {READY_DEADLINE_S}s. Last logs:\n{logs}")


# ── commands ────────────────────────────────────────────────────────────────────
def cmd_up(_: argparse.Namespace) -> None:
    if not exists("network", NET):
        sh("docker", "network", "create", NET)
    for vol in (HISTORY_VOL, STATE_VOL, PREDICTIONS_VOL):
        sh("docker", "volume", "create", vol)
    if not exists("container", REGISTRY):
        sh("docker", "run", "-d", "--name", REGISTRY, "--restart", "unless-stopped",
           "-p", f"{REGISTRY_PORT}:5000", "-v", "aip2-prod-images:/var/lib/registry", REGISTRY_IMAGE)
    if not exists("container", ROUTER):
        sh("docker", "run", "-d", "--name", ROUTER, "--network", NET, "--restart", "unless-stopped",
           "-p", f"{ROUTER_PORT}:80", "-v", f"{STATE_VOL}:/state", ROUTER_IMAGE)
        # Until the first release there is nothing to route to: answer 503, not 502.
        sh("docker", "exec", "-i", ROUTER, "sh", "-c", "cat > /etc/nginx/conf.d/default.conf",
           stdin="server { listen 80; location / { return 503 'no release yet\\n'; } }\n")
        sh("docker", "exec", ROUTER, "nginx", "-s", "reload")
    say(f"up: registry localhost:{REGISTRY_PORT}, router localhost:{ROUTER_PORT} (from your laptop)")


def cmd_history(a: argparse.Namespace) -> None:
    """Copy the claims history into the prod volume (the Lab 11 docker-cp pattern)."""
    src = ROOT / a.path
    if not src.exists():
        raise SystemExit(f"{src} not found -- run `dvc pull` or `dvc repro` first")
    loader = "aip2-prod-loader"
    sh("docker", "rm", "-f", loader, check=False)
    sh("docker", "create", "--name", loader, "-v", f"{HISTORY_VOL}:/data", ROUTER_IMAGE)
    sh("docker", "cp", str(src), f"{loader}:/data/history.parquet")
    sh("docker", "rm", loader)
    say(f"history: {a.path} -> volume {HISTORY_VOL}")


def cmd_release(a: argparse.Namespace) -> None:
    state = load_state()
    if state["canary"]:
        raise SystemExit(f"a canary is already running ({state['canary']['container']}): "
                         "finish or roll it back first")
    if state["stable"] and state["stable"]["image"] == a.image:
        say(f"{a.image} is already the stable release -- nothing to do")   # re-runs are safe
        return
    t0 = time.perf_counter()
    sh("docker", "pull", a.image, capture=False)      # deploy what CI pushed -- never rebuild here
    name = start(a.image)
    say(f"candidate {name} started; waiting for healthy")
    say(f"healthy in {wait_healthy(name):.1f}s")
    entry = {"container": name, "image": a.image}

    if not state["stable"]:                            # first release: nothing to compare with
        route(name)
        state["stable"] = entry
        log(state, "first-release", **entry)
        save_state(state)
        say(f"released {a.image} in {time.perf_counter() - t0:.1f}s (first release, no canary)")
        return

    base = start(state["stable"]["image"], BASELINE)   # the old version, as fresh as the canary
    wait_healthy(base)
    route(state["stable"]["container"], name, a.canary, base)
    state["canary"] = entry
    log(state, "canary-start", percent=a.canary, **entry)
    save_state(state)

    check = subprocess.run([sys.executable, str(ROOT / "labs/lab12/canary_check.py"),
                            "--url", ROUTER_URL, "--requests", str(a.requests)])
    if check.returncode != 0:
        say("canary check FAILED -> rolling back the canary")
        cmd_rollback(argparse.Namespace())
        raise SystemExit(1)

    old = state["stable"]
    route(name)                                        # 100% to the new version
    sh("docker", "rm", "-f", BASELINE)
    sh("docker", "stop", old["container"])             # stopped, not removed: fast rollback
    if state["previous"] and state["previous"]["container"] != name:
        sh("docker", "rm", "-f", state["previous"]["container"], check=False)
    state.update(stable=entry, canary=None, previous=old)
    log(state, "promoted", **entry)
    save_state(state)
    say(f"promoted {a.image} in {time.perf_counter() - t0:.1f}s; previous kept stopped: {old['container']}")


def cmd_rollback(_: argparse.Namespace) -> None:
    t0 = time.perf_counter()
    state = load_state()
    if state["canary"]:                                # abort a canary: just stop routing to it
        bad = state["canary"]
        route(state["stable"]["container"])
        sh("docker", "rm", "-f", bad["container"], BASELINE, check=False)
        state["canary"] = None
        log(state, "canary-rolled-back", **bad)
    elif state["previous"]:                            # undo the last promotion
        prev, cur = state["previous"], state["stable"]
        sh("docker", "start", prev["container"])
        wait_healthy(prev["container"])
        route(prev["container"])
        sh("docker", "stop", cur["container"])
        state.update(stable=prev, previous=cur)
        log(state, "rolled-back", to=prev["image"], **{"from": cur["image"]})
    else:
        raise SystemExit("nothing to roll back to")
    save_state(state)
    say(f"rollback done in {time.perf_counter() - t0:.1f}s; serving {state['stable']['image']}")


def cmd_trial(a: argparse.Namespace) -> None:
    """Run IMAGE as canary + a baseline beside stable, MEASURE only, then remove both.

    Nothing is promoted and the state is untouched. Use it to learn what your pools
    look like before you decide what judge() should call a failure.
    """
    state = load_state()
    if not state["stable"] or state["canary"]:
        raise SystemExit("trial needs a stable release and no canary running")
    name = start(a.image, "aip2-prod-trial")
    base = start(state["stable"]["image"], BASELINE)
    try:
        wait_healthy(name)
        wait_healthy(base)
        route(state["stable"]["container"], name, a.canary, base)
        for i in range(a.runs):
            print(f"-- trial run {i + 1}/{a.runs}", flush=True)
            subprocess.run([sys.executable, str(ROOT / "labs/lab12/canary_check.py"), "--url", ROUTER_URL,
                            "--requests", str(a.requests), "--measure-only"], check=True)
    finally:
        route(state["stable"]["container"])
        sh("docker", "rm", "-f", name, base, check=False)


def cmd_status(_: argparse.Namespace) -> None:
    if not exists("container", ROUTER):
        raise SystemExit("not up -- run: python labs/lab12/deploy.py up")
    s = load_state()
    for role in ("stable", "canary", "previous"):
        print(f"{role:<9} {s[role]['image'] if s[role] else '-'}")
    print("\nlast events:")
    for e in s["log"][-6:]:
        print(f"  {e['at']}  {e['event']:<20} {e.get('image', e.get('to', ''))}")


def cmd_down(_: argparse.Namespace) -> None:
    names = sh("docker", "ps", "-aq", "--filter", "label=aip2.prod=1").split()
    for n in names + [ROUTER, REGISTRY]:
        sh("docker", "rm", "-f", n, check=False)
    for v in (HISTORY_VOL, STATE_VOL, PREDICTIONS_VOL, "aip2-prod-images"):
        sh("docker", "volume", "rm", v, check=False)
    sh("docker", "network", "rm", NET, check=False)
    say("down: prod containers, volumes and network removed")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("up")
    h = sub.add_parser("history")
    h.add_argument("--path", default="artifacts/features/history.parquet")
    r = sub.add_parser("release")
    r.add_argument("image", help=f"e.g. localhost:{REGISTRY_PORT}/claims-triage:<git-sha>")
    r.add_argument("--canary", type=int, default=10, help="percent of traffic to the candidate")
    r.add_argument("--requests", type=int, default=400, help="claims sent during the canary check")
    t = sub.add_parser("trial")
    t.add_argument("image")
    t.add_argument("--runs", type=int, default=5)
    t.add_argument("--canary", type=int, default=10)
    t.add_argument("--requests", type=int, default=400)
    for name in ("rollback", "status", "down"):
        sub.add_parser(name)
    a = ap.parse_args()
    {"up": cmd_up, "history": cmd_history, "release": cmd_release, "rollback": cmd_rollback,
     "trial": cmd_trial, "status": cmd_status, "down": cmd_down}[a.cmd](a)


if __name__ == "__main__":
    main()
