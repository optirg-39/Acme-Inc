# "Acme Inc — CSV Importer & Progress Visualizer

Welcome to Fulfil — a fast, pragmatic, and scalable CSV product importer built for humans and machines.
This project demonstrates a real-world pattern: accept large CSV uploads, import them into PostgreSQL asynchronously using Celery, and show live progress to the user via a tiny, elegant frontend.

Think of this repository as a tiny factory: a conveyor belt (FastAPI) accepts crates (CSV files), places them on a worker line (Celery + Redis), which carefully unpacks and merges each product into the catalogue (Postgres). While the work happens, a friendly dashboard shows progress in real time.

---

## Table of Contents

- What it is
- Features (highlights)
- Quick start (one-liners)
- Development (run locally)
- Docker compose (recommended dev stack)
- Project layout
- API (brief contract)
- Frontend (what the UI does)
- Implementation notes & engineering decisions
- Troubleshooting & FAQs
- Next steps & ideas
- License

---

## What it is

Fulfil is a small, production-minded example app that implements:

- FastAPI backend that accepts CSV file uploads via `/upload` and returns a `task_id` immediately.
- Celery worker (Redis broker) that processes CSVs asynchronously in memory-friendly chunks and performs efficient upserts into PostgreSQL.
- Redis-backed progress tracker so clients can poll `/progress/{task_id}` and get percent/status updates.
- A minimal, responsive static frontend (`/`) where users can upload CSVs, watch a progress bar, and retry on failure.

This codebase is intentionally opinionated: simple defaults, pragmatic patterns, and clear places to extend for production.

---

## Features (highlights)

- Accepts very large CSVs (streamed and processed in chunks)
- SKU normalization (case-insensitive): `SKU`, `sku`, and `Sku` are treated the same
- Deduplication within import batches (last occurrence wins)
- Upsert semantics: `INSERT ... ON CONFLICT (sku) DO UPDATE` for concurrency-safe merges
- Real-time user-facing progress stored in Redis per task
- Lightweight vanilla JS frontend (no frameworks) with drag-n-drop and retry
- Docker Compose file to bring up Postgres + Redis + app + worker quickly

---

## Quick start (the 2-minute path)

If you already have Docker and Docker Compose installed, this is the fastest way to try everything locally.

1. From the project root:

```bash
# start Postgres, Redis, FastAPI and Celery
docker-compose up --build
```

2. Open your browser:

```
http://localhost:8000
```

3. Upload a CSV (columns: `name,sku,description`). Watch the progress, and enjoy.

---

## Development — run locally without Docker

1. Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

2. Install Python dependencies:

```bash
pip install -r requirements.txt
```

3. Start Postgres and Redis (examples using Docker):

```bash
docker run -d --name postgres -e POSTGRES_PASSWORD=password -p 5432:5432 postgres:15
docker run -d --name redis -p 6379:6379 redis:7
# create the database
docker exec postgres psql -U postgres -c "CREATE DATABASE fulfil_db;"
```

4. Start the FastAPI app (in one terminal):

```bash
uvicorn app.main:app --reload
```

5. Start the Celery worker (in another terminal):

```bash
celery -A app.celery_worker.celery_app worker --loglevel=info
```

6. Visit `http://localhost:8000` and upload a CSV.

---

## Important environment variables

The apps use sensible defaults, but you can override with environment variables:

- `DATABASE_URL` — SQLAlchemy database URL (default: `postgresql://postgres:password@localhost:5432/fulfil_db`)
- `REDIS_URL` — Redis URL (default: `redis://localhost:6379/0`)
- `CELERY_RESULT_BACKEND` — Celery result backend (defaults to `REDIS_URL`)

Example:

```bash
export DATABASE_URL="postgresql://postgres:password@localhost:5432/fulfil_db"
export REDIS_URL="redis://localhost:6379/0"
export CELERY_RESULT_BACKEND="$REDIS_URL"
```

---

## Project layout (short)

```
fulfil_app/
├── app/
│   ├── main.py                 # FastAPI app, static file serving, CORS
│   ├── celery_worker.py        # Celery app config (Redis broker)
│   ├── database.py             # SQLAlchemy engine/session
│   ├── models.py               # Product model (SQLAlchemy)
│   ├── routes/upload.py        # /upload and /progress endpoints
│   ├── tasks/import_csv.py     # Celery task that processes CSVs
│   ├── utils/progress_tracker.py # Redis progress helpers
│   └── static/                 # Frontend files (index.html, style.css, script.js)
├── docker-compose.yml         # Local dev stack: postgres, redis, app, celery
├── Dockerfile                 # Image for app
├── requirements.txt
├── README.md
└── readme_fulfil.md           # (you are reading it)
```

---

## API (contract)

POST /upload

- Request: multipart form with `file` (CSV)
- Response: `{ "task_id": "<uuid>" }` — the import will happen asynchronously

GET /progress/{task_id}

- Response: `{ "task_id": "...", "percent": int, "status": "Queued|Parsing CSV|Importing|Completed|Failed", "detail": string|null }`

Notes: the frontend polls `/progress/{task_id}` every ~3 seconds and updates the UI.

---

## Frontend — quick notes

The UI is intentionally tiny and dependency-free. It is located in `app/static/`:

- `index.html` — upload form, progress area, retry flow
- `style.css` — modern, minimal styling with smooth transitions
- `script.js` — `CSVUploader` class encapsulating upload + polling logic

Behavior:

- File validation ensures `.csv` extension
- On upload, backend returns `task_id`; the UI starts polling
- Progress updates until `Completed` or `Failed`
- On failure, a friendly message and "Retry" button are shown

---

## Implementation & engineering choices

- SQLAlchemy is used for DB mapping; Postgres is the canonical DB for this example due to its `ON CONFLICT` upsert support.
- Celery + Redis are used for background processing and as a lightweight progress store.
- CSVs are processed in chunks (default 10,000 rows) for memory efficiency.
- Within-batch SKU duplicates are deduplicated (last occurrence wins) to avoid SQL errors like "ON CONFLICT DO UPDATE command cannot affect row a second time".
- SKUs are normalized to lowercase to enforce case-insensitive uniqueness.
- The app uses `Base.metadata.create_all()` for convenience in dev; in production use Alembic.

---

## Troubleshooting (fast)

- "database does not exist": create it (`docker exec postgres psql -U postgres -c "CREATE DATABASE fulfil_db;"`) or set `DATABASE_URL` to an existing DB.
- "Received unregistered task": restart the Celery worker so it imports the task module; ensure `celery_app.autodiscover_tasks(['app.tasks'])` is present in `app/celery_worker.py` and `app/tasks/__init__.py` imports task modules.
- "ON CONFLICT ... cannot affect row a second time": the CSV had duplicate SKUs in the same batch; the worker now deduplicates per batch before upsert.
- Progress not updating: verify Redis is reachable and `REDIS_URL` is correct (`redis-cli -h <host> -p <port> ping` → `PONG`).

---

## Tips & next steps (ideas you can try)

- Add WebSocket support so the backend pushes progress updates instead of polling.
- Add authentication / JWT to secure the upload endpoint.
- Add file size limits and pre-upload validation for headers.
- Add S3 multipart uploads for very large files stored in object storage.
- Add Alembic migrations and CI to manage schema changes.
- Add tests (unit + integration) for tasks and endpoints.

---

## Contact & Contribution

If you want more features, improvements, or a guided walkthrough, open a PR or an issue in this repo. Contributions and ideas are warmly welcomed — this is meant to be a helpful template you can adapt to your needs.

---

## License

This project is provided under the MIT License. Use it, adapt it, and make it better.

---

Thanks for trying Fulfil — may your imports be fast and your SKUs unique. 🎯
