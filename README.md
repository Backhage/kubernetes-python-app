# Kubernetes Python App

A dependency-free Python application skeleton for Kubernetes. It is initialized
with `uv` and uses the project virtual environment at `.venv`.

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

The included deployment uses `/healthz` for readiness and `/livez` for liveness.
Kubernetes sends `SIGTERM` during termination; the app exits cleanly within the
configured 30-second grace period.

## Test

```sh
PYTHONPATH=src UV_CACHE_DIR=/tmp/uv-cache uv \
run python -m unittest discover -s tests
```
