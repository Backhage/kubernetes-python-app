import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from opentelemetry import propagate, trace
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from kubernetes_python_app.telemetry import create_tracer_provider, initialize_tracing


class TelemetryTests(unittest.TestCase):
    def secure_mtls_environment(self, directory: str) -> dict[str, str]:
        paths = {
            "OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE": "ca.pem",
            "OTEL_EXPORTER_OTLP_TRACES_CLIENT_CERTIFICATE": "client.pem",
            "OTEL_EXPORTER_OTLP_TRACES_CLIENT_KEY": "client-key.pem",
        }
        for filename in paths.values():
            Path(directory, filename).touch()
        return {variable: str(Path(directory, filename)) for variable, filename in paths.items()}

    def test_unconfigured_exporter_is_not_created(self) -> None:
        def exporter_factory(_endpoint: str) -> InMemorySpanExporter:
            raise AssertionError("an exporter must not be created without an endpoint")

        provider = create_tracer_provider("test-service", None, exporter_factory)
        provider.shutdown()

    def test_configured_exporter_receives_traces(self) -> None:
        exporter = InMemorySpanExporter()
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, self.secure_mtls_environment(directory)):
                provider = create_tracer_provider(
                    "test-service",
                    "https://collector:4317",
                    exporter_factory=lambda _endpoint: exporter,
                )
            try:
                with provider.get_tracer(__name__).start_as_current_span("meaningful-work"):
                    pass
                provider.force_flush()
                self.assertEqual(
                    [span.name for span in exporter.get_finished_spans()], ["meaningful-work"]
                )
            finally:
                provider.shutdown()

    def test_plaintext_endpoint_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be an https URL"):
            create_tracer_provider("test-service", "http://collector:4317")

    def test_missing_mtls_credentials_are_rejected(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "TRACES_CERTIFICATE"):
                create_tracer_provider("test-service", "https://collector:4317")

    def test_insecure_export_configuration_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            environment = self.secure_mtls_environment(directory)
            environment["OTEL_EXPORTER_OTLP_INSECURE"] = "true"
            with patch.dict(os.environ, environment, clear=True):
                with self.assertRaisesRegex(ValueError, "not permitted"):
                    create_tracer_provider("test-service", "https://collector:4317")

    def test_w3c_trace_context_round_trips_trace_id(self) -> None:
        provider = create_tracer_provider("test-service", None)
        with patch.dict("os.environ", {"OTEL_EXPORTER_OTLP_ENDPOINT": ""}):
            tracing = initialize_tracing()
        try:
            self.assertIsInstance(propagate.get_global_textmap(), TraceContextTextMapPropagator)

            with provider.get_tracer(__name__).start_as_current_span("meaningful-work") as span:
                carrier: dict[str, str] = {}
                propagate.inject(carrier)
                extracted = propagate.extract(carrier)

            extracted_span = trace.get_current_span(extracted)
            self.assertIn("traceparent", carrier)
            self.assertEqual(
                extracted_span.get_span_context().trace_id,
                span.get_span_context().trace_id,
            )
        finally:
            provider.shutdown()
            tracing.shutdown()
