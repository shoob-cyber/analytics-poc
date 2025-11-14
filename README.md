# analytics-pocs

Small analytics PoC with three services:

Quickstart (Docker Compose)

Small analytics proof-of-concept composed of three services:

- `ingestion` — FastAPI service that accepts `POST /event` and pushes events to a Redis Stream.
- `processor` — background worker that reads the Redis Stream, persists raw events in Postgres and updates aggregated tables.
- `reporting` — FastAPI service that exposes `GET /stats` to read aggregated statistics.

----

**Architecture Decision**

Asynchronous processing is implemented using Redis Streams as the queueing mechanism.

- Why Redis Streams: lightweight, simple to run in Docker, supports consumer groups and message IDs, and allows both streaming and ad-hoc reads.
- Flow: `ingestion` performs `XADD` to append an event to `events_stream`. The `processor` joins a consumer group and uses `XREADGROUP` to receive messages, processes and persists them into Postgres, then `XACK`s and (optionally) `XDEL`s messages.
- Benefits: decouples API request latency from backend processing; `ingestion` responds quickly while the heavy work (DB writes, aggregates) happens asynchronously in the worker. Consumer groups allow multiple workers to scale processing.

docker-compose ps
----

**Setup Instructions**

Two supported modes: Docker Compose (recommended for full stack) or local Python virtualenv with external Redis/Postgres.

1) Docker Compose (full stack)

- Requirements: Docker Desktop (with WSL2 on Windows) installed and running.
- From the repository root:

```powershell
docker-compose up -d
docker-compose ps
```

- Initialize the database schema inside the Postgres container:

```powershell
Get-Content .\schema.sql -Raw | docker exec -i analytics-pocs-postgres-1 psql -U postgres -d analytics -f -
```

- The Docker Compose file starts Redis and Postgres and maps ports to the host. The APIs and worker run from the host virtualenv in development (see below), or you can containerize them if preferred.

2) Local virtual environment (development)

- Create and activate venv (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -U pip
pip install -r .\ingestion\requirements.txt
pip install -r .\processor\requirements.txt
pip install -r .\reporting\requirements.txt
```

- Configure env files (copy examples and fill values):

```powershell
copy .\ingestion\.env.example .\ingestion\.env
# copy/create processor/.env and reporting/.env similarly if required
```

- Start services (requires Redis and Postgres accessible at the configured URLs, Docker compose provides these on ports 6379 and 5432):

```powershell
# start ingestion API
.\.venv\Scripts\python.exe -m uvicorn ingestion.main:app --host 127.0.0.1 --port 8001

# start reporting API
.\.venv\Scripts\python.exe -m uvicorn reporting.main:app --host 127.0.0.1 --port 8002

# start worker (foreground)
.\.venv\Scripts\python.exe processor\worker.py
```

Notes:
- `ingestion` reads `REDIS_URL` (default `redis://localhost:6379/0`) and `STREAM_KEY` (default `events_stream`).
- `processor` reads `PG_DSN` (default `dbname=analytics user=postgres password=postgres host=localhost port=5432`).

----

**API Usage (examples)**

1) POST /event — send an event to the ingestion API

Example curl (JSON body):

```bash
curl -X POST http://127.0.0.1:8001/event \
  -H "Content-Type: application/json" \
  -d '{
    "site_id": "site-abc-123",
    "event_type": "page_view",
    "path": "/pricing",
    "user_id": "user-123",
    "timestamp": "2025-11-15T12:34:56Z"
  }'
```

Successful response:

```json
{"status":"accepted","id":"1763153030617-0"}
```

2) GET /stats — query aggregated stats

Query for a site and specific date:

```bash
curl "http://127.0.0.1:8002/stats?site_id=site-abc-123&date=2025-11-15"
```

Query for overall aggregates (no date param):

```bash
curl "http://127.0.0.1:8002/stats?site_id=site-abc-123"
```

Response example:

```json
{
  "site_id": "site-abc-123",
  "date": "2025-11-15",
  "total_views": 123,
  "unique_users": 45,
  "top_paths": [{"path": "/pricing", "views": 30}, {"path": "/", "views": 20}]
}
```

----

**Health & Debugging**

- `GET /health` on the ingestion API returns a masked `REDIS_URL` and `redis_ping` to help debugging connectivity.
- To observe stream contents directly in the Redis container:

```powershell
docker exec analytics-pocs-redis-1 redis-cli XLEN events_stream
docker exec analytics-pocs-redis-1 redis-cli XRANGE events_stream - +
```

If the worker removes messages after processing, entries may be transient; temporarily stop the worker to observe messages.

----

**Security & Git hygiene**

- Do NOT commit `.env` or secrets. Use `.env.example` files to document variables.
- Before pushing a public repo, run a secret scan (e.g. `gitleaks detect` or `detect-secrets`) and remove secrets from history if any are found.

----

If you want, I can next add `pre-commit` hooks (secret scanning + formatting) and a GitHub Actions workflow to run a smoke test on each push.

