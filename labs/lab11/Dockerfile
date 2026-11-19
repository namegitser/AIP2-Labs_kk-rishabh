# Lab 11 -- the v2 claims-triage service.
#
#   docker build -f labs/lab11/Dockerfile -t claims:lab11 .
#   docker run -d --name claims-lab11 -p 18003:8000 -v claims-history-lab11:/data:ro claims:lab11
#
# The image carries code and model only. The claims history is DATA: it reaches
# the container at run time on a volume mounted at /data (RUNSHEET §4.3).
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
# Serving dependencies only (the base [project] set, which includes pyarrow).
RUN uv sync --frozen --no-dev --no-default-groups --no-install-project

FROM python:3.12-slim

WORKDIR /app
RUN useradd --create-home --uid 10001 app \
 && mkdir /predictions && chown app /predictions

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
ENV MODEL_DIR=/app/artifacts/bundle
ENV HISTORY_PATH=/data/history.parquet
ENV OMP_NUM_THREADS=1

# app.py imports features.py and telemetry.py from its own folder: the shared definition.
COPY labs/lab11/app.py labs/lab11/features.py labs/lab11/telemetry.py ./
COPY artifacts/bundle artifacts/bundle

USER app

HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
