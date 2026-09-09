# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so the layer is cached across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code + serialized model + server config.
COPY app ./app
COPY gunicorn.conf.py .
COPY forest_fire_model.pkl .

ENV ENVIRONMENT=production \
    PORT=8000

# Run as a non-root user.
RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

# Gunicorn with Uvicorn workers for a production-grade multi-worker server.
CMD ["gunicorn", "app.main:app", "-c", "gunicorn.conf.py"]
