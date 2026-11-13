# Policy History service. Build from the REPO ROOT:
#   docker build -f labs/lab10/Dockerfile -t histsvc:lab10 .
# Data is NOT in the image: mount it read-only at /data at run time, e.g.
#   docker run -d --name histsvc -p 18002:8000 -v histdata:/data:ro histsvc:lab10

FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

WORKDIR /app
COPY pyproject.toml uv.lock ./
# serving dependencies only, plus the train group for pyarrow (parquet); no dvc/mlflow/pytest
RUN uv sync --frozen --no-dev --no-default-groups --group train --no-install-project \
 && rm -rf /app/.venv/lib/python3.12/site-packages/pyarrow/tests
# ^ pyarrow ships test fixtures as *.parquet; drop them so "no parquet in the image" holds literally


FROM python:3.12-slim

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY labs/lab10/app.py labs/lab10/app.py

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

USER 10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "app:app", "--app-dir", "labs/lab10", "--host", "0.0.0.0", "--port", "8000"]
