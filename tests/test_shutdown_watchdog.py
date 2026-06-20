import os
import unittest
from unittest.mock import patch

from kubernetes_python_app.main import _ShutdownWatchdog, termination_grace_period_seconds


class ShutdownWatchdogTests(unittest.TestCase):
    def test_completed_worker_does_not_log_a_warning(self) -> None:
        watchdog = _ShutdownWatchdog(0.05, warning_margin_seconds=0.01)

        with self.assertNoLogs("kubernetes_python_app.main", level="WARNING"):
            watchdog.start()
            watchdog.complete()
            watchdog.join(timeout=1)

    def test_running_worker_logs_a_warning_once(self) -> None:
        watchdog = _ShutdownWatchdog(0.02, warning_margin_seconds=0.01)

        with self.assertLogs("kubernetes_python_app.main", level="WARNING") as logs:
            watchdog.start()
            watchdog.join(timeout=1)

        self.assertEqual(len(logs.records), 1)
        self.assertIn("Kubernetes may send SIGKILL in 0 seconds", logs.output[0])

    @patch.dict(os.environ, {"TERMINATION_GRACE_PERIOD_SECONDS": "5"})
    def test_grace_period_must_leave_time_for_the_warning(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be greater than 5"):
            termination_grace_period_seconds()

    @patch.dict(os.environ, {"TERMINATION_GRACE_PERIOD_SECONDS": "invalid"})
    def test_grace_period_must_be_an_integer(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            termination_grace_period_seconds()
