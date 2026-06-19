"""Application-wide lifecycle state."""

from threading import Event


class ApplicationContext:
    """Shares the shutdown state with all application work.

    Long-running loops should use ``context.shutdown_requested`` as their
    condition, or ``context.wait_for_shutdown(timeout)`` instead of ``sleep``.
    """

    def __init__(self) -> None:
        self._shutdown = Event()

    @property
    def shutdown_requested(self) -> bool:
        return self._shutdown.is_set()

    def request_shutdown(self) -> None:
        self._shutdown.set()

    def wait_for_shutdown(self, timeout: float | None = None) -> bool:
        """Wait for shutdown; returns True when shutdown was requested."""
        return self._shutdown.wait(timeout)
