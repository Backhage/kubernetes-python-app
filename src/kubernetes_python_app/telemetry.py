"""OpenTelemetry tracing configuration for the application."""

import os
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

from opentelemetry import propagate, trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

DEFAULT_SERVICE_NAME = "kubernetes-python-app"
MTLS_CERTIFICATE_ENVIRONMENT_VARIABLES = (
    "OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE",
    "OTEL_EXPORTER_OTLP_TRACES_CLIENT_CERTIFICATE",
    "OTEL_EXPORTER_OTLP_TRACES_CLIENT_KEY",
)
INSECURE_ENVIRONMENT_VARIABLES = (
    "OTEL_EXPORTER_OTLP_INSECURE",
    "OTEL_EXPORTER_OTLP_TRACES_INSECURE",
)


def _create_otlp_exporter(endpoint: str) -> SpanExporter:
    return OTLPSpanExporter(endpoint=endpoint)


def validate_otlp_configuration(endpoint: str | None) -> None:
    """Require an explicitly secure OTLP endpoint with mounted mTLS credentials."""
    if not endpoint:
        return

    parsed_endpoint = urlparse(endpoint)
    if parsed_endpoint.scheme != "https" or not parsed_endpoint.netloc:
        raise ValueError("OTEL_EXPORTER_OTLP_ENDPOINT must be an https URL")

    for variable in INSECURE_ENVIRONMENT_VARIABLES:
        if os.getenv(variable, "").lower() == "true":
            raise ValueError(f"{variable}=true is not permitted; OTLP requires mTLS")

    for variable in MTLS_CERTIFICATE_ENVIRONMENT_VARIABLES:
        path = os.getenv(variable)
        if not path:
            raise ValueError(f"{variable} must reference a mounted mTLS credential")
        if not Path(path).is_file():
            raise ValueError(f"{variable} does not reference a readable file: {path}")


def create_tracer_provider(
    service_name: str,
    endpoint: str | None,
    exporter_factory: Callable[[str], SpanExporter] = _create_otlp_exporter,
) -> TracerProvider:
    """Create a provider that exports traces only when an endpoint is configured."""
    validate_otlp_configuration(endpoint)
    provider = TracerProvider(resource=Resource.create({SERVICE_NAME: service_name}))
    if endpoint:
        provider.add_span_processor(BatchSpanProcessor(exporter_factory(endpoint)))
    return provider


class Tracing:
    """Owns the process tracing provider and its graceful shutdown."""

    def __init__(self, provider: TracerProvider) -> None:
        self._provider = provider

    def shutdown(self) -> None:
        self._provider.shutdown()


def initialize_tracing() -> Tracing:
    """Install W3C propagation and the optional OTLP/gRPC trace exporter."""
    propagate.set_global_textmap(TraceContextTextMapPropagator())
    provider = create_tracer_provider(
        service_name=os.getenv("OTEL_SERVICE_NAME", DEFAULT_SERVICE_NAME),
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"),
    )
    trace.set_tracer_provider(provider)
    return Tracing(provider)
