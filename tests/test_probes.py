import json
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from kubernetes_python_app.context import ApplicationContext
from kubernetes_python_app.http_server import ProbeServer


def request(url: str) -> tuple[int, dict[str, str]]:
    try:
        with urlopen(url) as response:  # noqa: S310 - local test server
            return response.status, json.loads(response.read())
    except HTTPError as error:
        try:
            return error.code, json.loads(error.read())
        finally:
            error.close()


class ProbeServerTests(unittest.TestCase):
    def test_probes_reflect_lifecycle(self) -> None:
        context = ApplicationContext()
        server = ProbeServer(context, "127.0.0.1", 0)
        server.start()
        base_url = f"http://127.0.0.1:{server.port}"
        try:
            self.assertEqual(
                request(f"{base_url}/healthz"), (200, {"status": "healthy"})
            )
            self.assertEqual(request(f"{base_url}/livez"), (200, {"status": "live"}))

            context.request_shutdown()
            self.assertEqual(
                request(f"{base_url}/healthz"), (503, {"status": "shutting_down"})
            )
            self.assertEqual(request(f"{base_url}/livez"), (200, {"status": "live"}))
        finally:
            server.stop()
