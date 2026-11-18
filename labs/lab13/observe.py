#!/usr/bin/env python3
"""Lab 13 -- the observability stack for "production" on this laptop.  PROVIDED.

    python labs/lab13/observe.py up                 # Prometheus + Jaeger + Grafana
    python labs/lab13/observe.py up --no-grafana    # short on disk: Grafana is 1.8 GB
    python labs/lab13/observe.py dashboard          # (re)load labs/lab13/dashboard.json
    python labs/lab13/observe.py down

Three stores, three jobs -- the same split you will meet at any employer:

    service ──OTLP metrics──► aip2-prod-prometheus  (:18090)  numbers over time
            ──OTLP traces───► aip2-prod-jaeger      (:18686)  one request, step by step
                              aip2-prod-grafana     (:18300)  dashboards over both

The services send; nothing scrapes them. Prometheus 3 accepts OpenTelemetry
metrics directly (--web.enable-otlp-receiver), Jaeger 2 accepts OTLP traces, so
there is no collector in between. On a real system you would add one (to batch,
filter and route); here it would be one more container to explain.

Open, from your laptop: http://localhost:18300 (Grafana), :18090 (Prometheus),
:18686 (Jaeger). Everything is on the aip2-prod network that deploy.py created.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "labs/lab12"))
from deploy import JAEGER, NET, PROMETHEUS, exists, say, sh  # noqa: E402

GRAFANA = "aip2-prod-grafana"
IMAGES = {PROMETHEUS: "prom/prometheus:v3.14.0", JAEGER: "jaegertracing/jaeger:2.21.0",
          GRAFANA: "grafana/grafana:13.2.2"}
GRAFANA_URL = "http://host.docker.internal:18300"      # from inside the course container
DEADLINE_S = 90


def run(name: str, *args: str) -> None:
    if exists("container", name):
        return
    sh("docker", "run", "-d", "--name", name, "--network", NET, "--restart", "unless-stopped",
       "--label", "aip2.observe=1", *args)


def grafana(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(GRAFANA_URL + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or b"{}")


def wait_grafana() -> None:
    t0 = time.time()
    while time.time() - t0 < DEADLINE_S:
        try:
            if grafana("GET", "/api/health").get("database") == "ok":
                return
        except OSError:
            pass
        time.sleep(1)
    raise SystemExit(f"Grafana not answering on {GRAFANA_URL} after {DEADLINE_S}s: docker logs {GRAFANA}")


def cmd_dashboard(_: argparse.Namespace | None = None) -> None:
    dash = json.loads((ROOT / "labs/lab13/dashboard.json").read_text())
    grafana("POST", "/api/dashboards/db", {"dashboard": dash, "overwrite": True})
    say(f"dashboard loaded: http://localhost:18300/d/{dash['uid']}")


def cmd_up(a: argparse.Namespace) -> None:
    if not exists("network", NET):
        raise SystemExit("no aip2-prod network -- run: python labs/lab12/deploy.py up")
    run(PROMETHEUS, "-p", "18090:9090", IMAGES[PROMETHEUS],
        "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus",
        "--web.enable-otlp-receiver", "--storage.tsdb.retention.time=7d")
    run(JAEGER, "-p", "18686:16686", IMAGES[JAEGER])
    say("prometheus http://localhost:18090   jaeger http://localhost:18686")
    if a.no_grafana:
        return
    run(GRAFANA, "-p", "18300:3000",
        # A lab machine, not a shared one: no login. Never do this on a real server.
        "-e", "GF_AUTH_ANONYMOUS_ENABLED=true", "-e", "GF_AUTH_ANONYMOUS_ORG_ROLE=Admin",
        "-e", "GF_AUTH_DISABLE_LOGIN_FORM=true", "-e", "GF_ANALYTICS_REPORTING_ENABLED=false",
        IMAGES[GRAFANA])
    wait_grafana()
    for ds in ({"name": "Prometheus", "uid": "prom", "type": "prometheus", "access": "proxy",
                "url": f"http://{PROMETHEUS}:9090", "isDefault": True},
               {"name": "Jaeger", "uid": "jaeger", "type": "jaeger", "access": "proxy",
                "url": f"http://{JAEGER}:16686"}):
        try:
            grafana("POST", "/api/datasources", ds)
        except urllib.error.HTTPError as e:
            if e.code != 409:                          # 409 = already there
                raise
    cmd_dashboard()
    say("grafana http://localhost:18300")


def cmd_down(_: argparse.Namespace) -> None:
    for name in IMAGES:
        sh("docker", "rm", "-f", name, check=False)
    say("observability stack removed (its data with it)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("up")
    u.add_argument("--no-grafana", action="store_true")
    sub.add_parser("dashboard")
    sub.add_parser("down")
    a = ap.parse_args()
    {"up": cmd_up, "dashboard": cmd_dashboard, "down": cmd_down}[a.cmd](a)


if __name__ == "__main__":
    main()
