# ingestion/main.py
# FastAPI ingestion service: POST /event -> push to Redis Stream

import os
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
STREAM_KEY = os.getenv("STREAM_KEY", "events_stream")

r = redis.Redis.from_url(REDIS_URL, decode_responses=True)

app = FastAPI(title="Ingestion Service")

class Event(BaseModel):
    site_id: str = Field(..., example="site-abc-123")
    event_type: str = Field(..., example="page_view")
    path: str | None = Field(None, example="/pricing")
    user_id: str | None = Field(None, example="user-123")
    timestamp: str = Field(..., example="2025-11-12T19:30:01Z")

@app.post("/event")
async def post_event(ev: Event, request: Request):
    # Validate ISO timestamp (allow Z)
    ts = ev.timestamp
    try:
        # convert 'Z' to '+00:00' for fromisoformat
        _ = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        raise HTTPException(status_code=400, detail="invalid timestamp, use ISO8601 with timezone (e.g. 2025-11-12T19:30:01Z)")
    # push event to Redis Stream (fields as flat dict)
    payload = ev.dict()
    # Redis needs string values; ensure None -> empty string
    payload = {k: (v if v is not None else "") for k, v in payload.items()}
    # XADD
    try:
        r.xadd(STREAM_KEY, payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"failed to push to queue: {e}")
    return {"status": "accepted"}
