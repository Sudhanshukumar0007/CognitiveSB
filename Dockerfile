# syntax=docker/dockerfile:1.7
# One image for the API (gunicorn) and the background worker (celery); the
# command differs per service (see docker-compose.yml).
#
# Build args:
#   EMBED_PROVIDER=huggingface  (default) bundles CPU-only torch + the embedding model
#   EMBED_PROVIDER=bedrock or keyword skips torch entirely
ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf \
    APP_ENV=production \
    DATABASE_PATH=/data/db/shadowbyte.db \
    UPLOAD_DIR=/data/uploads \
    VECTOR_STORE_DIR=/data/vectors

WORKDIR /app

# Fully pinned, hash-checked dependencies (CFG-01).
COPY requirements.txt requirements-hf.in ./
RUN pip install --require-hashes -r requirements.txt

ARG EMBED_PROVIDER=huggingface
ARG EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
# CPU-only torch + model weights baked into the image, so containers never
# download a model at cold start (PERF-02, CFG-06).
RUN if [ "$EMBED_PROVIDER" = "huggingface" ]; then \
        pip install torch --index-url https://download.pytorch.org/whl/cpu \
        && pip install -r requirements-hf.in \
        && python -c "import os; from sentence_transformers import SentenceTransformer; SentenceTransformer(os.environ['EMBED_MODEL'])" \
        && chmod -R a+rX /opt/hf ; \
    fi

ENV EMBED_PROVIDER=${EMBED_PROVIDER} HF_HUB_OFFLINE=1
RUN pip check
COPY . .
RUN python -c "from loaders.loader_manager import load_source; from processing.chunker import Chunker; import tasks"

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/db /data/uploads /data/vectors \
    && chown -R app:app /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"

CMD ["gunicorn", "-c", "gunicorn.conf.py", "app:create_app()"]
