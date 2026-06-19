"""Executable service with Kubernetes-aware shutdown handling."""

import logging
import os
import signal

from .context import ApplicationContext
from .http_server import ProbeServer

LOGGER = logging.getLogger(__name__)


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
    server = ProbeServer(context, os.getenv("HOST", "0.0.0.0"), int(os.getenv("PORT", "8080")))

    def handle_shutdown(signum: int, _frame: object) -> None:
        if not context.shutdown_requested:
            LOGGER.info("received signal %s; starting graceful shutdown", signum)
            context.request_shutdown()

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
        LOGGER.info("shutdown complete")


if __name__ == "__main__":
    main()
