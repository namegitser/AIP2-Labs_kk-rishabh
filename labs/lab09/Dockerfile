FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-default-groups --no-install-project

FROM python:3.12-slim

WORKDIR /app
RUN useradd --uid 10001 app

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
ENV MODEL_DIR=/app/artifacts/bundle

COPY labs/lab09/app.py labs/lab09/app.py
COPY artifacts/bundle artifacts/bundle

USER app

HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "app:app", "--app-dir", "labs/lab09", "--host", "0.0.0.0", "--port", "8000"]

