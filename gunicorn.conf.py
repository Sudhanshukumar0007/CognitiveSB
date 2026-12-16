"""Gunicorn settings for production (DEP-01).

gthread workers: chat responses are long-lived SSE streams, and a sync worker
would be blocked for the whole stream. Each worker process serves THREADS
concurrent requests.
"""

import os

bind = os.getenv("GUNICORN_BIND", "0.0.0.0:8000")
worker_class = "gthread"
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
threads = int(os.getenv("GUNICORN_THREADS", "8"))

# LLM streams can take a while; the proxy in front has a matching read timeout.
timeout = int(os.getenv("GUNICORN_TIMEOUT", "180"))
graceful_timeout = 30
keepalive = 5

# Recycle workers periodically to contain memory growth from ML libraries.
max_requests = 1000
max_requests_jitter = 100

# Client IP/scheme come from the reverse proxy via werkzeug ProxyFix (TRUSTED_PROXY_HOPS).
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
access_log_format = '%(h)s "%(r)s" %(s)s %(b)s %(L)ss rid=%({x-request-id}o)s'
