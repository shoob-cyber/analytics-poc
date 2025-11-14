# processor/worker.py
# Background worker that reads Redis Stream, writes to Postgres and updates aggregates.

import os
import time
from datetime import datetime
import redis
import psycopg2
from psycopg2.extras import execute_values
from psycopg2 import sql

# Config (use env or defaults)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
STREAM_KEY = os.getenv("STREAM_KEY", "events_stream")
GROUP = os.getenv("REDIS_GROUP", "processor_group")
CONSUMER = os.getenv("REDIS_CONSUMER", "worker-1")
PG_DSN = os.getenv("PG_DSN", "dbname=analytics user=postgres password=postgres host=localhost port=5432")

# Connect to Redis and Postgres
r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
# Create consumer group if not exists
try:
    r.xgroup_create(STREAM_KEY, GROUP, id='0', mkstream=True)
except redis.exceptions.ResponseError:
    # group already exists
    pass

# Postgres connection
conn = psycopg2.connect(PG_DSN)
conn.autocommit = True

def process_event_record(fields: dict):
    """
    fields: dict coming from Redis stream (string values)
    """
    site_id = fields.get("site_id") or None
    event_type = fields.get("event_type") or None
    path = fields.get("path") or None
    user_id = fields.get("user_id") or None
    ts_raw = fields.get("timestamp")
    if not (site_id and event_type and ts_raw):
        # invalid event; skip
        return

    try:
        ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
    except Exception:
        ts = datetime.utcnow()

    date = ts.date()

    with conn.cursor() as cur:
        # Insert raw event
        cur.execute(
            """
            INSERT INTO events (site_id, event_type, path, user_id, timestamp)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (site_id, event_type, path, user_id, ts)
        )

        # Maintain path_counts table
        cur.execute(
            """
            INSERT INTO path_counts (site_id, date, path, views)
            VALUES (%s, %s, %s, 1)
            ON CONFLICT (site_id, date, path)
            DO UPDATE SET views = path_counts.views + 1
            """,
            (site_id, date, path)
        )

        # Maintain daily_users (to compute unique_users)
        if user_id:
            cur.execute(
                """
                INSERT INTO daily_users (site_id, date, user_id)
                VALUES (%s, %s, %s)
                ON CONFLICT (site_id, date, user_id) DO NOTHING
                """,
                (site_id, date, user_id)
            )
            # update unique_users from count
            cur.execute(
                """
                INSERT INTO daily_stats (site_id, date, total_views, unique_users)
                VALUES (%s, %s, 1, 1)
                ON CONFLICT (site_id, date) DO UPDATE
                SET total_views = daily_stats.total_views + 1,
                    unique_users = (
                        SELECT COUNT(*) FROM daily_users du WHERE du.site_id = daily_stats.site_id AND du.date = daily_stats.date
                    )
                """,
                (site_id, date)
            )
        else:
            # no user_id -> just increment total_views
            cur.execute(
                """
                INSERT INTO daily_stats (site_id, date, total_views, unique_users)
                VALUES (%s, %s, 1, 0)
                ON CONFLICT (site_id, date) DO UPDATE
                SET total_views = daily_stats.total_views + 1
                """,
                (site_id, date)
            )

def main_loop():
    print("Worker started, reading from stream:", STREAM_KEY)
    while True:
        try:
            items = r.xreadgroup(GROUP, CONSUMER, {STREAM_KEY: ">"}, count=50, block=5000)
            if not items:
                continue
            for stream_key, messages in items:
                for message_id, fields in messages:
                    try:
                        process_event_record(fields)
                        # Acknowledge message
                        r.xack(STREAM_KEY, GROUP, message_id)
                        # Optionally delete message to keep stream small
                        r.xdel(STREAM_KEY, message_id)
                    except Exception as e:
                        print("Error processing message", message_id, e)
                        # leave as pending for manual reprocess
        except Exception as e:
            print("Worker loop error:", e)
            time.sleep(1)

if __name__ == "__main__":
    main_loop()
