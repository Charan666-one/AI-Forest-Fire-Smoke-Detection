"""Gunicorn configuration for the production ASGI server.

Run with:  gunicorn app.main:app -c gunicorn.conf.py
"""

import multiprocessing
import os

# Bind to all interfaces on the configured port.
bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"

# Uvicorn worker for ASGI (FastAPI). Default worker count scales with cores but
# stays small since inference is CPU-bound and each worker loads the model.
workers = int(os.getenv("WEB_CONCURRENCY", min(multiprocessing.cpu_count(), 4)))
worker_class = "uvicorn.workers.UvicornWorker"

# Recycle workers periodically to bound memory growth.
max_requests = 1000
max_requests_jitter = 100

# Timeouts.
timeout = 30
graceful_timeout = 30
keepalive = 5

# Logging to stdout/stderr for container log collection.
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
