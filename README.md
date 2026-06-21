# Kubernetes Python App

A Python application skeleton for Kubernetes with no runtime dependencies. Its
development toolchain uses `uv`, Ruff, and Pyright in the project virtual
environment at `.venv`.

## Run locally

```sh
PYTHONPATH=src UV_CACHE_DIR=/tmp/uv-cache uv run python -m kubernetes_python_app.main
curl http://localhost:8080/healthz
curl http://localhost:8080/livez
curl http://localhost:8080/metrics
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

## Observability

`GET /metrics` exposes Prometheus-compatible process, Python runtime, and
application shutdown-state metrics on the application port. Configure Prometheus
to scrape `http://<pod-ip>:8080/metrics` (normally through a Service or PodMonitor).

Tracing uses OpenTelemetry and W3C Trace Context propagation. When trace export
is enabled, this application requires an OpenTelemetry Collector configured for
mTLS. Set the following environment variables from read-only Kubernetes Secret
volume mounts:

```sh
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE=/var/run/otel-tls/ca.pem
OTEL_EXPORTER_OTLP_TRACES_CLIENT_CERTIFICATE=/var/run/otel-tls/client.pem
OTEL_EXPORTER_OTLP_TRACES_CLIENT_KEY=/var/run/otel-tls/client-key.pem
```

The endpoint must use `https://`; plaintext OTLP and `OTEL_EXPORTER_OTLP*_INSECURE=true`
are rejected at startup. The Collector certificate must be valid for the service
DNS name, and its TLS listener must require and validate this application's
client certificate. Set `OTEL_SERVICE_NAME` to override the default
`kubernetes-python-app` service name. When no endpoint is configured, tracing
remains initialized but sends no data, which keeps local runs and clusters
without a Collector quiet.

The application exports traces only; metrics are not also sent through OTLP.
The current server intentionally does not trace `/livez`, `/healthz`, or
`/metrics`, and the placeholder worker does not create spans. When adding
business HTTP handlers, outbound clients, queues, or background jobs, instrument
those meaningful boundaries so W3C `traceparent` context is extracted and passed
to downstream work.

## Test

```sh
PYTHONPATH=src UV_CACHE_DIR=/tmp/uv-cache uv \
run python -m unittest discover -s tests
```
