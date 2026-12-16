# CognitiveSB

[![CI and delivery](https://github.com/Sudhanshukumar0007/CognitiveSB/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sudhanshukumar0007/CognitiveSB/actions/workflows/ci.yml)

CognitiveSB runs **ShadowByte**, a study app that turns documents and video transcripts into a searchable workspace. Ask questions with citations, generate notes and quizzes, review spaced-repetition flashcards, or explore a mind map.

**Deployment status** — Ready for a single Linux Docker host with persistent storage. The tested low-memory setup uses SQLite keyword search, Redis and a Celery worker. Live sign-in, email delivery and AI generation require your own provider configuration. Before opening registration, review the [launch checklist](DEPLOYMENT.md#build-and-start) and [privacy draft](PRIVACY.md).

[Hosting options and AWS setup](DEPLOYMENT.md) · [CI/CD](#cicd) · [Development](#local-development) · [API](#api)

## Quick start with Docker Compose

1. Install Docker with Compose and copy `.env.sample` to `.env` on a new installation. Keep this file private.
2. Follow the [environment example](DEPLOYMENT.md#prepare-the-host). Set `CORS_ORIGINS=http://127.0.0.1:8080` for local use, configure Groq or Bedrock, and supply the Supabase URL and public key. Only legacy HS256 projects need the backend JWT secret.
3. Set `EMBED_PROVIDER=keyword` for local full-text search without a model download. For semantic search choose `huggingface` or `bedrock`.
4. From the project root, build and start the stack.

```bash
docker compose config --quiet
docker compose build api
docker compose build web
docker compose up -d --no-build --wait --wait-timeout 240
docker compose ps -a
curl -fsS http://127.0.0.1:8080/api/ready
```

Open [ShadowByte](http://127.0.0.1:8080). The migration job should exit with status 0. The ready endpoint checks the database and broker. Test an upload to confirm that the worker can index it. For public access, use the [HTTPS instructions](DEPLOYMENT.md#build-and-start). For an upgrade, [back up the volume and rebuild legacy indexes](DEPLOYMENT.md#updating-and-backing-up) first.

## CI/CD

[GitHub Actions](.github/workflows/ci.yml) uses read-only repository permissions. The workflow has three stages.

| Trigger | What runs |
|---|---|
| Pull request or push to `main` | Python lint, formatting, tests and dependency audit. Frontend lint, type checking, tests, production build and dependency audit. On success, a disposable Compose test checks startup, unauthenticated access, a signed upload, worker processing, search and deletion. |
| Successful `main` run | Publishes a downloadable `shadowbyte-<commit>` artifact containing `shadowbyte.zip` and its SHA-256 checksum for 14 days. The ZIP contains deployment sources and sample settings. Live credentials and user files stay on the host. |
| Manual run on `main` with **Deploy** selected | Repeats the checks, verifies the artifact, deploys over SSH to the configured production environment and checks readiness. Regular pushes never contact a production host. |

Use [Actions → CI and delivery](https://github.com/Sudhanshukumar0007/CognitiveSB/actions/workflows/ci.yml) to download the artifact or run the workflow. See [one-time deployment configuration](DEPLOYMENT.md#github-actions-deployment) before selecting **Deploy**.

To test the production stack without paid API calls or a real account, run `python scripts/smoke_compose.py`. To create a local release ZIP, run `python scripts/smoke_compose.py --package`.

![ShadowByte Demo](assets/demo.gif)

---

## Screenshots

| Dashboard | Study Chat |
|---|---|
| ![Dashboard](assets/dashboard.png) | ![Chat](assets/chat.png) |

| MCQ Quiz | Short Answer |
|---|---|
| ![Quiz](assets/quiz.png) | ![Short Answer](assets/short_answer.png) |

| Flashcards | Mind Map |
|---|---|
| ![Flashcards](assets/flashcards.png) | ![Mind Map](assets/mindmap.png) |

---

## What it does

Upload a PDF, DOCX, PPTX or TXT file, or paste a YouTube URL with an accessible transcript.

- **4 chat modes** — Simple (real-world examples), Technical (precise, architecture-level), Exam Prep (high-yield definitions and traps), Teach Back (you explain, it critiques against your material)
- **Structured notes** — key topics extracted with difficulty ratings, click any topic to go deeper
- **MCQ quiz** — auto-generated multiple choice with hints and difficulty tags
- **Short answer practice** — LLM-graded answers with specific feedback
- **Flashcards** — spaced repetition with SM-2 algorithm, tracks mastery across cards
- **Interactive mind map** — click any node to ask the AI about that specific concept

---

## Tech Stack

**Backend**
- Python 3.12, Flask (app factory) served by Gunicorn (`gthread` workers for SSE)
- LangChain with LLMs from **Groq** or **AWS Bedrock** (configurable, with cross-provider fallback)
- Embeddings from local **HuggingFace sentence-transformers** or **Bedrock Titan**
- SQLite FTS5 keyword search or FAISS semantic search, with one index per study session
- Celery + Redis for ingestion and generation jobs (with time limits, retries, and fast-fail broker timeouts)
- SQLite (WAL, foreign keys enabled) with versioned migrations
- Supabase Auth (HS256 / JWKS JWT verified server-side), Flask-Limiter rate limiting
- Pydantic output validation, structured request-ID logging, optional Sentry (`SENTRY_DSN`)

**Frontend**
- React 19, TypeScript, Vite (route-level code splitting)
- Tailwind CSS, Framer Motion, React Force Graph 2D
- React Router, Lucide Icons, Sonner and Vitest for unit tests

**Infra & CI**
- Docker & Docker Compose (`web` nginx + `api` + `worker` + `redis` + one-shot `migrate`)
- GitHub Actions CI (Ruff, pytest, `pip-audit`, ESLint, `tsc`, Vitest, Vite build, `npm audit`, Docker builds)

---

## Architecture

```
Browser ──► nginx (SPA + /api proxy, security headers)
               │
               ▼
          Gunicorn / Flask API ── verifies Supabase JWT, rate limits, owns-session checks
               │   enqueue                     ▲ status / results
               ▼                               │
             Redis ◄──────────────────── Celery worker
                                               │
             ingestion: load → chunk → keyword or vector index per session
             generation: notes / flashcards / quiz / mind map (schema-validated LLM JSON)

Shared volume (/data): SQLite DB · per-session search indexes · in-flight uploads
LLM provider:  Groq | AWS Bedrock  (primary + optional fallback)
```

```
.
├── app.py                  # Flask app factory (auth, CORS, errors, security headers)
├── config.py               # Validated settings (fails fast on missing/unsafe config)
├── db.py                   # SQLite layer + migrations (`python -m db migrate`)
├── celery_app.py / tasks.py# Background jobs (ingestion + generation)
├── gunicorn.conf.py        # Production server settings
├── agents/                 # Prompts, Pydantic output schemas, RAG chat workflow
├── llm/                    # Provider factory (Groq/Bedrock), generator, error classification
├── loaders/                # PDF, DOCX, PPTX, TXT, YouTube loaders
├── processing/             # Chunker, embedder, context sampling, graph extractor
├── retrieval/              # Isolated keyword and FAISS indexes
├── routes/                 # Flask API blueprints
├── utils/                  # Auth, rate limiter, task runner, logging/metrics
├── scripts/                # Data migration, release packaging and Compose smoke test
├── evals/                  # Live provider RAG evaluation (run_rag_eval.py)
├── tests/                  # pytest suite (no network needed)
├── frontend/               # Vite + React app (+ Dockerfile / nginx.conf)
├── .github/workflows/      # CI, artifact delivery and optional deployment
├── Dockerfile              # API + worker image
├── docker-compose.yml      # web · api · worker · redis · migrate
├── DEPLOYMENT.md           # Hosting, HTTPS, updates and backups
└── PRIVACY.md              # Draft data handling & third-party processor disclosure
```

---

## API

All routes are under `/api` and require `Authorization: Bearer <Supabase access token>`, except `/health` and `/ready`. A session is only visible to the user who created it.

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/health` | Liveness |
| `GET` | `/api/ready` | Readiness (database + broker) |
| `POST` | `/api/upload` | Upload a file (multipart `file`) or `{"youtube_url": ...}` |
| `POST` | `/api/chat` | Stream a chat answer (SSE). Body: `{message, session_id, mode}` |
| `GET` | `/api/sessions` | List your sessions (with mastery %) |
| `GET` | `/api/sessions/<id>/messages` | Chat history |
| `GET` | `/api/progress/<id>` | Quiz scores and flashcard mastery for a session |
| `DELETE` | `/api/sessions/<id>` | Delete a session and all its data |
| `DELETE` | `/api/account/data` | Delete all study data while keeping your login |
| `GET` / `POST` | `/api/notes/<id>` · `/api/notes/generate/<id>` | Notes |
| `GET` / `POST` | `/api/flashcards/<id>` · `/api/flashcards/generate/<id>` | Flashcards |
| `POST` | `/api/flashcards/rate` | Rate a card (SM-2 scheduling) |
| `GET` / `POST` | `/api/quiz/<id>` · `/api/quiz/generate/<id>` | Quiz (`{difficulty, count}`, `count` clamped 1–20) |
| `POST` | `/api/quiz/grade` | Grade a short answer server-side: `{session_id, question_id, user_answer}` |
| `GET` / `POST` | `/api/graph/<id>` · `/api/graph/generate/<id>` | Mind map (capped at `GRAPH_MAX_LLM_CALLS`) |
| `GET` | `/api/fact/<id>` | A fact from your material (cached per session) |
| `GET` | `/api/task/<task_id>` | Poll a background job you started |

Generation endpoints return `202 {"task_id"}` when queued; poll `/api/task/<task_id>`. Oversized uploads return `413`, rate-limited calls return `429`, broker outages in production return `503`, and every response includes `X-Request-Id`.

---

## Local development

Requires **Python 3.12** (see `.python-version`; `pyproject.toml` allows `>=3.11,<3.15`) and **Node.js 24**.

**1. Backend**

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Mac/Linux

# On Linux/Docker/CI use the hash-checked lockfile:
#   pip install --require-hashes -r requirements.txt
# On Windows/macOS install from requirements.in:
pip install -r requirements.in

# Only needed for local HuggingFace embeddings (EMBED_PROVIDER=huggingface):
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-hf.in

pip install -r requirements-dev.txt
cp .env.sample .env             # then fill it in (see Configuration)
```

**2. Frontend**

```bash
cd frontend
cp .env.example .env            # Supabase URL + anon key
npm ci
```

**3. Run each service in its own terminal from the repository root**

```bash
python app.py                                                       # API on :5000 (auto-migrates dev DB with backup)
python -m celery -A celery_app.celery worker --loglevel=info --pool=prefork --concurrency=2  # Linux/Mac
# On Windows, Celery requires --pool=solo:
#   python -m celery -A celery_app.celery worker --loglevel=info --pool=solo
cd frontend && npm run dev                                          # http://localhost:5173
```

Redis is optional in development: with `EAGER_TASKS=true` (the dev default) jobs run inline when no broker is reachable. Start one with `docker run -d -p 6379:6379 redis:7.4-alpine` to exercise the real queue.

**Checks & RAG Eval**

```bash
ruff check . && ruff format --check . && pytest
(cd frontend && npm run lint && npm run typecheck && npm test && npm run build)

# Optional online RAG quality eval (uses real configured LLM/embedding keys):
python evals/run_rag_eval.py
```

**Upgrading data from an older version**

```bash
python scripts/migrate_legacy_data.py
```

This backs up SQLite before a schema upgrade, applies migrations, builds per-session indexes for any unindexed sessions, and reports ownerless sessions (which are inaccessible after the auth fix). Only assign ownerless sessions after verifying ownership. See the migration script’s `--help` for options.

---

## Configuration

Backend settings are loaded and validated at startup by `config.py` (see `.env.sample`). The app refuses to boot if required values are missing or unsafe for `APP_ENV=production`.

| Variable | Purpose |
|---|---|
| `APP_ENV` / `APP_VERSION` | `development` or `production` (production enforces stricter checks); version reported by `/api/health` |
| `LLM_PROVIDER` / `LLM_MODEL` | `groq` (default `openai/gpt-oss-120b`) or `bedrock` (`LLM_MODEL` required) |
| `LLM_FALLBACK_PROVIDER` / `LLM_FALLBACK_MODEL` | Optional fallback, may be a different provider |
| `EMBED_PROVIDER` / `EMBED_MODEL` | `huggingface` (local `all-MiniLM-L6-v2`) or `bedrock` (`amazon.titan-embed-text-v2:0`), or `keyword` (local FTS5, no model) |
| `GROQ_API_KEY` | Required when any Groq model is configured |
| `AWS_REGION` | Required for Bedrock. Credentials come from the standard AWS chain: **IAM role in production**; `AWS_PROFILE` or access keys locally |
| `SUPABASE_JWT_SECRET` / `SUPABASE_URL` / `JWT_AUDIENCE` | Token verification (HS256 secret and/or JWKS for asymmetric keys; `JWT_AUDIENCE` defaults to `authenticated`) |
| `REDIS_URL`, `RATE_LIMIT_STORAGE_URI` | Broker/result backend and rate-limit storage (`memory://` is rejected in production) |
| `EAGER_TASKS` | Dev fallback to run tasks inline if Redis is down (defaults to `true` in dev; must be `false` in production) |
| `CORS_ORIGINS` | Allowed browser origins (required in production) |
| `TRUSTED_PROXY_HOPS` | Reverse proxy hops for `ProxyFix` (defaults to `1` in production) |
| `DATABASE_PATH`, `UPLOAD_DIR`, `VECTOR_STORE_DIR` | Local storage paths (mounted under `/data` in Docker) |
| `MAX_UPLOAD_MB`, `RATE_LIMIT_*`, `GRAPH_MAX_LLM_CALLS`, `GENERATION_CONTEXT_CHARS` | Upload limit, rate limits, and LLM cost caps |
| `YOUTUBE_PROXY_URL` | Proxy for transcript fetching (YouTube blocks many cloud IPs) |
| `SENTRY_DSN`, `LOG_LEVEL`, `LOG_JSON` | Observability (`LOG_JSON` defaults to `true` in production) |
| `LANGCHAIN_TRACING_V2` | Off (`false`) by default — enabling sends document text and chats to LangSmith |

Switching `EMBED_PROVIDER`/`EMBED_MODEL` requires re-indexing: `python scripts/migrate_legacy_data.py --rebuild-all`.

**Frontend (`frontend/.env`)** — Vite only reads env files from `frontend/` (see `frontend/.env.example`); for Docker Compose builds, pass these via root `.env` build args:

| Variable | Purpose |
|---|---|
| `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` | Required; app throws at startup if missing |
| `VITE_ENABLE_GOOGLE_AUTH` | Set `true` only after enabling Google in Supabase |
| `VITE_API_BASE_URL` | Defaults to `/api` (works with Vite proxy and nginx); set full URL only for split hosting |

---

## Deployment

Start with the [free hosting and AWS guide](DEPLOYMENT.md). It covers single-host Docker Compose, HTTPS, Supabase setup, cost limits, smoke tests, migration and backup. The recommended small-server configuration uses Groq and `EMBED_PROVIDER=keyword` for local SQLite search without torch. The default `huggingface` configuration retains semantic retrieval.

**Upgrading an existing deployment** requires a one-time search index rebuild. The app no longer loads pickle-based indexes. See [updating and backing up](DEPLOYMENT.md#updating-and-backing-up) before migrating data.

---

## Persistence & Data Layer

- **SQLite (WAL)** in `db.py`, with versioned migrations and automatic backups before upgrades
- **Sessions**: extracted text, status (`processing` / `ready` / `failed`), owner, generated study material
- **Messages**: full chat history per session (last 6 turns sent as context)
- **Spaced repetition**: SM-2 schedule keyed by `(session_id, card_id)`
- **Progress**: quiz scores and flashcard mastery per session
- **Search indexes**: one FAISS or SQLite FTS5 index per session in `VECTOR_STORE_DIR`, removed with the session
- **Uploads** are deleted as soon as ingestion finishes

---

## Quality, security & known limits

- **Regression tests** cover JWT verification, ownership, uploads, data integrity, retrieval and worker failures. See [backend tests](tests/) and [frontend tests](frontend/src/lib/).
- **Hardening applied:** fail-closed Supabase JWT auth on all `/api/*` routes, per-session FAISS indexes, magic-byte upload validation (`%PDF-`, ZIP for DOCX/PPTX, non-binary TXT), prompt-injection delimiters, Pydantic-validated LLM JSON, server-side quiz grading, atomic SQLite updates (`BEGIN IMMEDIATE`), strict CSP & security headers, and `DELETE /api/account/data`.
- **Privacy:** [`PRIVACY.md`](PRIVACY.md) is a factual draft covering storage, retention, and third-party processors — fill in the bracketed fields and review before publishing.
- **Known limits:** single-host SQLite + shared `/data` volume (multi-host scaling requires Postgres + pgvector + S3/Supabase Storage). The dashboard erases study data. Supabase account deletion remains an operator action.

---

## Built by

[Sudhanshu Kumar](https://github.com/Sudhanshukumar0007) — 2nd year CS student building AI systems.
Part of the larger **Aira** project — a modular AI OS connecting multiple specialized agents.
