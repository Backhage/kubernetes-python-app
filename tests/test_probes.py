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
            self.assertEqual(request(f"{base_url}/healthz"), (200, {"status": "healthy"}))
            self.assertEqual(request(f"{base_url}/livez"), (200, {"status": "live"}))

            context.request_shutdown()
            self.assertEqual(request(f"{base_url}/healthz"), (503, {"status": "shutting_down"}))
            self.assertEqual(request(f"{base_url}/livez"), (200, {"status": "live"}))
        finally:
            server.stop()

    def test_metrics_expose_process_and_shutdown_state(self) -> None:
        context = ApplicationContext()
        server = ProbeServer(context, "127.0.0.1", 0)
        server.start()
        base_url = f"http://127.0.0.1:{server.port}"
        try:
            with urlopen(f"{base_url}/metrics") as response:  # noqa: S310 - local test server
                body = response.read().decode()
                self.assertEqual(response.status, 200)
                self.assertTrue(response.headers["Content-Type"].startswith("text/plain"))

            self.assertIn("process_start_time_seconds", body)
            self.assertIn("kubernetes_python_app_shutdown_requested 0.0", body)

            context.request_shutdown()
            with urlopen(f"{base_url}/metrics") as response:  # noqa: S310 - local test server
                body = response.read().decode()
            self.assertIn("kubernetes_python_app_shutdown_requested 1.0", body)
        finally:
            server.stop()
