"""Executable service with Kubernetes-aware shutdown handling."""

import logging
import os
import signal
from threading import Event, Thread

from .context import ApplicationContext
from .http_server import ProbeServer
from .telemetry import initialize_tracing

LOGGER = logging.getLogger(__name__)

DEFAULT_TERMINATION_GRACE_PERIOD_SECONDS = 30
WARNING_MARGIN_SECONDS = 5


def termination_grace_period_seconds() -> int:
    """Return the Kubernetes termination grace period configured for the app."""
    value = os.getenv(
        "TERMINATION_GRACE_PERIOD_SECONDS",
        str(DEFAULT_TERMINATION_GRACE_PERIOD_SECONDS),
    )
    try:
        grace_period = int(value)
    except ValueError as error:
        raise ValueError(
            "TERMINATION_GRACE_PERIOD_SECONDS must be an integer greater than 5"
        ) from error

    if grace_period <= WARNING_MARGIN_SECONDS:
        raise ValueError(
            f"TERMINATION_GRACE_PERIOD_SECONDS must be greater than {WARNING_MARGIN_SECONDS}"
        )
    return grace_period


class _ShutdownWatchdog:
    """Warn when SIGTERM has not stopped the worker before Kubernetes' deadline."""

    def __init__(
        self,
        termination_grace_period_seconds: float,
        warning_margin_seconds: float = WARNING_MARGIN_SECONDS,
    ) -> None:
        self._warning_delay_seconds = termination_grace_period_seconds - warning_margin_seconds
        self._warning_margin_seconds = warning_margin_seconds
        self._completed = Event()
        self._thread = Thread(target=self._warn_if_worker_is_still_running, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def complete(self) -> None:
        self._completed.set()

    def join(self, timeout: float | None = None) -> None:
        self._thread.join(timeout)

    def _warn_if_worker_is_still_running(self) -> None:
        if not self._completed.wait(self._warning_delay_seconds):
            LOGGER.warning(
                "worker has not stopped; Kubernetes may send SIGKILL in %.0f seconds",
                self._warning_margin_seconds,
            )


def run_worker(context: ApplicationContext) -> None:
    """Placeholder for application work.

    Replace this with real work. The wait makes the loop interruptible as soon
    as SIGTERM begins shutdown, rather than waiting for a sleep to expire.
    """
    while not context.wait_for_shutdown(timeout=1):
        LOGGER.debug("worker tick")


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    context = ApplicationContext()
    tracing = initialize_tracing()
    server = ProbeServer(context, os.getenv("HOST", "0.0.0.0"), int(os.getenv("PORT", "8080")))
    watchdog = _ShutdownWatchdog(termination_grace_period_seconds())

    def handle_shutdown(signum: int, _: object) -> None:
        if not context.shutdown_requested:
            LOGGER.info("received signal %s; starting graceful shutdown", signum)
            # Set this before starting the watchdog: signal handlers can be
            # re-entered, and a second SIGTERM must observe that shutdown is
            # already underway rather than trying to start the thread twice.
            context.request_shutdown()
            if signum == signal.SIGTERM:
                watchdog.start()

    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)
    server.start()
    LOGGER.info("probe server listening on port %s", server.port)

    try:
        run_worker(context)
    finally:
        # healthz becomes 503 before the HTTP server stops.
        context.request_shutdown()
        server.stop()
        watchdog.complete()
        tracing.shutdown()
        LOGGER.info("shutdown complete")


if __name__ == "__main__":
    main()
