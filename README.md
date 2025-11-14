# analytics-pocs

Small analytics PoC with three services:
- `ingestion` — FastAPI service that accepts POST /event and pushes to Redis Stream
- `processor` — worker that reads Redis Streams and writes to Postgres
- `reporting` — FastAPI service that serves aggregated stats

Quickstart (Docker Compose)

1. Start Docker Desktop (Windows) and ensure WSL2 integration is working.
2. From repo root:

```powershell
docker-compose up -d
docker-compose ps
```

3. Initialize DB schema (runs inside the Postgres container):

```powershell
Get-Content .\schema.sql -Raw | docker exec -i analytics-pocs-postgres-1 psql -U postgres -d analytics -f -
```

Local development (virtualenv)

1. Create and activate venv (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -U pip
pip install -r .\ingestion\requirements.txt
pip install -r .\processor\requirements.txt
pip install -r .\reporting\requirements.txt
```

2. Copy example env files and update credentials (do NOT commit `.env`):

```powershell
copy .\ingestion\.env.example .\ingestion\.env
# edit .\ingestion\.env to set REDIS_URL if needed
```

3. Start services locally (requires Redis and Postgres accessible at the configured URLs):

```powershell
# start ingestion
.\.venv\Scripts\python.exe -m uvicorn ingestion.main:app --host 127.0.0.1 --port 8001
# start reporting
.\.venv\Scripts\python.exe -m uvicorn reporting.main:app --host 127.0.0.1 --port 8002
# start worker
.\.venv\Scripts\python.exe processor\worker.py
```

Health and debugging

- The ingestion service exposes a lightweight `/health` endpoint that reports a masked `REDIS_URL` and whether it can ping Redis. Example:

```
GET http://127.0.0.1:8001/health
{
  "redis_url": "redis://127.0.0.1:6379",
  "redis_ping": true
}
```

Security

- Keep secrets out of source control. `.gitignore` already contains `.env` and common secret patterns. Use `.env.example` files to document required variables.
- If any secrets were committed previously, remove them from history and rotate credentials.

Contributing / Next steps

- Add `pre-commit` with secret scanning hooks (detect-secrets or gitleaks).
- Add CI workflow to run `docker-compose` and smoke tests.

