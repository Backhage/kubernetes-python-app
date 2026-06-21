"""HTTP probe server implemented with the Python standard library."""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import TYPE_CHECKING

from prometheus_client import CollectorRegistry, Gauge, generate_latest
from prometheus_client.exposition import CONTENT_TYPE_LATEST
from prometheus_client.gc_collector import GCCollector
from prometheus_client.platform_collector import PlatformCollector
from prometheus_client.process_collector import ProcessCollector

if TYPE_CHECKING:
    from .context import ApplicationContext


class ApplicationMetrics:
    """Prometheus metrics deliberately limited to useful process and lifecycle data."""

    def __init__(self) -> None:
        self._registry = CollectorRegistry(auto_describe=True)
        GCCollector(registry=self._registry)
        PlatformCollector(registry=self._registry)
        ProcessCollector(registry=self._registry)
        self._shutdown_requested = Gauge(
            "kubernetes_python_app_shutdown_requested",
            "Whether graceful shutdown has been requested (1 for yes, 0 for no).",
            registry=self._registry,
        )

    def render(self, shutdown_requested: bool) -> bytes:
        self._shutdown_requested.set(float(shutdown_requested))
        return generate_latest(self._registry)


class ProbeServer:
    def __init__(self, context: ApplicationContext, host: str, port: int) -> None:
        self.context = context
        self.metrics = ApplicationMetrics()
        self._server = ThreadingHTTPServer((host, port), self._handler())
        self._thread = Thread(target=self._server.serve_forever, name="probe-server")

    @property
    def port(self) -> int:
        return self._server.server_port

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        context = self.context
        metrics = self.metrics

        class ProbeHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
                if self.path == "/livez":
                    self._respond(HTTPStatus.OK, "live")
                elif self.path == "/healthz":
                    status = (
                        HTTPStatus.SERVICE_UNAVAILABLE
                        if context.shutdown_requested
                        else HTTPStatus.OK
                    )
                    self._respond(
                        status,
                        "shutting_down" if context.shutdown_requested else "healthy",
                    )
                elif self.path == "/metrics":
                    self._respond_metrics(metrics.render(context.shutdown_requested))
                else:
                    self._respond(HTTPStatus.NOT_FOUND, "not_found")

            def _respond(self, status: HTTPStatus, state: str) -> None:
                body = json.dumps({"status": state}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _respond_metrics(self, body: bytes) -> None:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", CONTENT_TYPE_LATEST)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *_args: object) -> None:
                # HTTP access logs are deliberately omitted from this minimal skeleton.
                return

        return ProbeHandler
