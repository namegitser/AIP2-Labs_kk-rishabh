FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-default-groups --no-install-project

FROM python:3.12-slim
WORKDIR /app
RUN useradd --uid 10001 --create-home app
COPY --from=builder /app/.venv /app/.venv
COPY labs/lab10/app.py /app/app.py
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
