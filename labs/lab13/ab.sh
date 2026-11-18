#!/usr/bin/env bash
# Lab 13 -- A/B two service images, back to back, telemetry on.  PROVIDED.
#
#   bash labs/lab13/ab.sh IMAGE_A IMAGE_B [ROUNDS]
#
# Each arm runs alone on port 18001, on the production network with the claims
# history and a scratch predictions volume, exporting telemetry exactly as in
# production. Load: 1 client, 8 clients, batches of 50 (10 s each), after a
# 3 s warm-up. Arms alternate, ROUNDS times (default 2): only same-session,
# back-to-back numbers can be compared (Lab 11).
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 IMAGE_A IMAGE_B [ROUNDS]"; exit 1; }
A=$1; B=$2; ROUNDS=${3:-2}
URL=http://host.docker.internal:18001
docker network inspect aip2-prod >/dev/null 2>&1 || { echo "no aip2-prod network: deploy.py up first"; exit 1; }
docker volume create aip2-ab-predictions >/dev/null
cleanup() { docker rm -f aip2-ab >/dev/null 2>&1 || true; docker volume rm aip2-ab-predictions >/dev/null 2>&1 || true; }
trap cleanup EXIT
for round in $(seq "$ROUNDS"); do
  for arm in A B; do
    img=$([ $arm = A ] && echo "$A" || echo "$B")
    docker rm -f aip2-ab >/dev/null 2>&1 || true
    docker run -d --name aip2-ab --network aip2-prod -p 18001:8000 \
      -v aip2-prod-history:/data:ro -v aip2-ab-predictions:/predictions \
      -e OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://aip2-prod-prometheus:9090/api/v1/otlp/v1/metrics \
      -e OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://aip2-prod-jaeger:4318/v1/traces \
      -e OTEL_SERVICE_NAME=claims-ab "$img" >/dev/null
    timeout 60 bash -c "until curl -sf $URL/ready >/dev/null; do sleep 0.2; done"
    timeout 30 python labs/lab11/load.py --url $URL --concurrency 1 --seconds 3 >/dev/null
    for args in "--concurrency 1" "--concurrency 8" "--batch 50 --concurrency 4"; do
      out=$(timeout 40 python labs/lab11/load.py --url $URL $args --seconds 10)
      echo "round $round  $arm  $img  $out"
    done
  done
done
