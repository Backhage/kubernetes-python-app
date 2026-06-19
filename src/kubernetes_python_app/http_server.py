"""HTTP probe server implemented with the Python standard library."""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .context import ApplicationContext


class ProbeServer:
    def __init__(self, context: ApplicationContext, host: str, port: int) -> None:
        self.context = context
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
                else:
                    self._respond(HTTPStatus.NOT_FOUND, "not_found")

            def _respond(self, status: HTTPStatus, state: str) -> None:
                body = json.dumps({"status": state}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *_args: object) -> None:
                # HTTP access logs are deliberately omitted from this minimal skeleton.
                return

        return ProbeHandler
