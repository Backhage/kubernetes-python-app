FROM python:3.14-slim

WORKDIR /app
COPY src ./src

ENV PYTHONPATH=/app/src

USER 10001
EXPOSE 8080
CMD ["python", "-m", "kubernetes_python_app.main"]
