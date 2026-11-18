"""Lab 13 -- telemetry and the prediction log for the claims service.  PROVIDED.

Two different kinds of record, for two different questions:

  TELEMETRY (OpenTelemetry -> the observability stack, seconds old)
      "Is the service healthy right now?"  request rate, latency, errors,
      decisions per second -- aggregated, cheap, looked at by the person on call.

  PREDICTION LOG (JSON lines on a volume, one line per decision)
      "Is the MODEL still right?"  Needs every input and every score, joined
      weeks later with the outcome (the label) when it finally arrives. Read by a
      batch job (monitor.py), not by a dashboard.

Use from app.py:

    import telemetry
    telemetry.setup(app)                       # once, after app = FastAPI(...)
    meter, tracer = telemetry.meter(), telemetry.tracer()
    LOG = telemetry.PredictionLog()            # writes /predictions/<container>.jsonl

Everything is configured from the environment, the OpenTelemetry way. deploy.py
sets OTEL_EXPORTER_OTLP_METRICS_ENDPOINT (Prometheus), OTEL_EXPORTER_OTLP_TRACES_ENDPOINT
(Jaeger), OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES. With no endpoint set
(tests, the dev server) nothing is exported and every instrument is a no-op:
telemetry must never be the reason a service fails.
"""
import json
import os
import socket
import threading
from pathlib import Path

from opentelemetry import metrics, trace

_ENDPOINTS = [os.environ.get(f"OTEL_EXPORTER_OTLP_{k}ENDPOINT") for k in ("", "METRICS_", "TRACES_")]


def setup(app) -> None:
    """Traces for every request, metrics every 5 s, both pushed over OTLP/HTTP."""
    if not any(_ENDPOINTS):
        return
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create()     # reads OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES
    tp = TracerProvider(resource=resource)
    tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(tp)
    reader = PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=5000)
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))
    # Health checks every second would drown the traces; leave them out.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,ready")


def meter():
    return metrics.get_meter("claims-triage")


def tracer():
    return trace.get_tracer("claims-triage")


class PredictionLog:
    """Append-only JSON lines, one file per container, safe across request threads.

    Data minimisation (Lab 10): log what the MODEL saw and what it said -- the
    feature row, the score, the decision, the version -- and ids to join the
    label later. Nothing else from the request.
    """

    def __init__(self, folder: str | None = None) -> None:
        folder = folder or os.environ.get("PREDICTION_LOG_DIR", "/predictions")
        self.path = Path(folder) / f"{socket.gethostname()}.jsonl"
        self.enabled = Path(folder).is_dir() and os.access(folder, os.W_OK)
        self._lock = threading.Lock()

    def write(self, rows: list[dict]) -> None:
        if not self.enabled or not rows:
            return
        text = "".join(json.dumps(r, default=str) + "\n" for r in rows)
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(text)
