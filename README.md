# Kubernetes Python App

A Python application skeleton for Kubernetes with no runtime dependencies. Its
development toolchain uses `uv`, Ruff, and Pyright in the project virtual
environment at `.venv`.

## Run locally

```sh
PYTHONPATH=src UV_CACHE_DIR=/tmp/uv-cache uv run python -m kubernetes_python_app.main
curl http://localhost:8080/healthz
curl http://localhost:8080/livez
```

## Lifecycle behavior

- `GET /healthz` returns `200` while accepting work and `503` once shutdown starts.
- `GET /livez` returns `200` while the process is alive.
- `SIGTERM` and `SIGINT` set the shared `ApplicationContext` shutdown event.
- Long-running work can use `context.wait_for_shutdown(timeout)` or
  `context.shutdown_requested` to exit promptly.
- After `SIGTERM`, the app logs a warning five seconds before its configured
  termination grace period expires if worker work has not stopped. Set
  `TERMINATION_GRACE_PERIOD_SECONDS` to match the Pod's
  `terminationGracePeriodSeconds` (both default to 30 seconds).

The included deployment uses `/healthz` for readiness and `/livez` for liveness.
Kubernetes sends `SIGTERM` during termination; the app exits cleanly within the
configured 30-second grace period.

## Test

```sh
PYTHONPATH=src UV_CACHE_DIR=/tmp/uv-cache uv \
run python -m unittest discover -s tests
```
