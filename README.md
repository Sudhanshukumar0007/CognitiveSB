# CognitiveSB


> Most study tools let you read passively. ShadowByte forces active recall — upload your material and get a Socratic tutor, structured notes, auto-generated quizzes, spaced repetition flashcards, and an interactive knowledge graph, all powered by a RAG pipeline that actually understands your content.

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

Upload a PDF, DOCX, PPTX, TXT, or YouTube URL. ShadowByte ingests it through a RAG pipeline and gives you:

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
- LangChain; LLMs from **Groq** or **AWS Bedrock** (configurable, with cross-provider fallback)
- Embeddings from local **HuggingFace sentence-transformers** or **Bedrock Titan**
- FAISS, one isolated index per study session
- Celery + Redis for ingestion and generation jobs (with time limits, retries, and fast-fail broker timeouts)
- SQLite (WAL, foreign keys enabled) with versioned migrations
- Supabase Auth (HS256 / JWKS JWT verified server-side), Flask-Limiter rate limiting
- Pydantic output validation, structured request-ID logging, optional Sentry (`SENTRY_DSN`)

**Frontend**
- React 19, TypeScript, Vite (route-level code splitting)
- Tailwind CSS, Framer Motion, React Force Graph 2D
- React Router, Lucide Icons, Sonner; Vitest for unit tests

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
             ingestion: load → chunk → embed → FAISS index per session
             generation: notes / flashcards / quiz / mind map (schema-validated LLM JSON)

Shared volume (/data): SQLite DB · per-session vector indexes · in-flight uploads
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
├── retrieval/              # Per-session FAISS indexes
├── routes/                 # Flask API blueprints
├── utils/                  # Auth, rate limiter, task runner, logging/metrics
├── scripts/                # One-off data migration for pre-audit data
├── evals/                  # Offline RAG quality evaluation (run_rag_eval.py)
├── tests/                  # pytest suite (no network needed)
├── frontend/               # Vite + React app (+ Dockerfile / nginx.conf)
├── .github/workflows/      # CI pipeline (backend, frontend, docker)
├── Dockerfile              # API + worker image
├── docker-compose.yml      # web · api · worker · redis · migrate
├── AUDIT.md                # Production-readiness audit findings
├── fixes.md                # Fix log and verification notes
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
| `DELETE` | `/api/account/data` | Delete all of your data |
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
npm install
```

**3. Run**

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
cd frontend && npm run lint && npm run typecheck && npm test && npm run build

# Optional online RAG quality eval (uses real configured LLM/embedding keys):
python evals/run_rag_eval.py
```

**Upgrading data from an older version**

```bash
python scripts/migrate_legacy_data.py
```

This backs up the SQLite DB, migrates the schema, builds per-session indexes for any unindexed sessions, and reports ownerless sessions (which are inaccessible after the auth fix). Pass `--assign-owner <your-supabase-user-id>` to claim legacy sessions (or `--delete-ownerless` to remove them) and `--remove-legacy-artifacts` to delete the old global FAISS files and `knowledge_graph.json`.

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

- **Audit & fix log:** [`AUDIT.md`](AUDIT.md) (85 findings) and [`fixes.md`](fixes.md) (historical findings and subsequent deployment fixes).
- **Hardening applied:** fail-closed Supabase JWT auth on all `/api/*` routes, per-session FAISS indexes, magic-byte upload validation (`%PDF-`, ZIP for DOCX/PPTX, non-binary TXT), prompt-injection delimiters, Pydantic-validated LLM JSON, server-side quiz grading, atomic SQLite updates (`BEGIN IMMEDIATE`), strict CSP & security headers, and `DELETE /api/account/data`.
- **Privacy:** [`PRIVACY.md`](PRIVACY.md) is a factual draft covering storage, retention, and third-party processors — fill in the bracketed fields and review before publishing.
- **Known limits:** single-host SQLite + shared `/data` volume (multi-host scaling requires Postgres + pgvector + S3/Supabase Storage). The dashboard erases study data. Supabase account deletion remains an operator action.

---

## Built by

[Sudhanshu Kumar](https://github.com/Sudhanshukumar0007) — 2nd year CS student building AI systems.
Part of the larger **Aira** project — a modular AI OS connecting multiple specialized agents.
