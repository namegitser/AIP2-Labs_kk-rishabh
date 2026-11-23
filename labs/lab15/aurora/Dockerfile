# syntax=docker/dockerfile:1
# Lab 15 -- Aurora in a box. Build from labs/lab15:
#   docker build -f aurora/Dockerfile -t aurora:airgap .
FROM python:3.12-slim AS runtime
RUN useradd --create-home --uid 10001 app \
 && mkdir /cache /traces && chown app /cache /traces
WORKDIR /app
COPY aurora/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY aurora/aip ./aip
COPY aurora/aurora_ref ./aurora_ref
COPY aurora/data/corpus ./data/corpus
COPY egress_log.py ./egress_log.py
# LITELLM_LOCAL_MODEL_COST_MAP: without it, `import litellm` fetches a price list
# from raw.githubusercontent.com (measured: the egress log catches it).
ENV PYTHONUNBUFFERED=1 AIP_PROFILE=env AIP_CACHE_DIR=/cache AIP_TRACE_DIR=/traces \
    LITELLM_LOCAL_MODEL_COST_MAP=True
USER app
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=120s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "aurora_ref.service:app", "--host", "0.0.0.0", "--port", "8000"]

# ---- the evaluation image: the service plus the golden set and the evaluator.
# Separate on purpose: the production image never carries the eval set (Lab 9).
FROM runtime AS eval
COPY aurora/evaluate.py ./evaluate.py
COPY aurora/data/eval ./data/eval
USER root
RUN mkdir /results && chown app /results
USER app
