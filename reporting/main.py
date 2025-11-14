# reporting/main.py
# FastAPI reporting service: GET /stats?site_id=...&date=YYYY-MM-DD

import os
from fastapi import FastAPI, HTTPException, Query
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import date as date_cls

PG_DSN = os.getenv("PG_DSN", "dbname=analytics user=postgres password=postgres host=localhost port=5432")

app = FastAPI(title="Reporting Service")
conn = psycopg2.connect(PG_DSN)
conn.autocommit = True

@app.get("/stats")
def get_stats(site_id: str = Query(...), date: str | None = Query(None)):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if date:
            try:
                date_parsed = date_cls.fromisoformat(date)
            except Exception:
                raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
            # Fetch daily_stats
            cur.execute("SELECT site_id, date, total_views, unique_users FROM daily_stats WHERE site_id=%s AND date=%s", (site_id, date_parsed))
            row = cur.fetchone()
            if not row:
                row = {"site_id": site_id, "date": date_parsed, "total_views": 0, "unique_users": 0}
            # get top paths
            cur.execute("SELECT path, views FROM path_counts WHERE site_id=%s AND date=%s ORDER BY views DESC LIMIT 10", (site_id, date_parsed))
            paths = cur.fetchall()
            return {
                "site_id": row["site_id"],
                "date": str(row["date"]),
                "total_views": int(row["total_views"]),
                "unique_users": int(row["unique_users"]),
                "top_paths": [{"path": r["path"], "views": int(r["views"])} for r in paths]
            }
        else:
            # aggregate across all dates
            cur.execute("SELECT SUM(total_views) as total_views, SUM(unique_users) as unique_users FROM daily_stats WHERE site_id=%s", (site_id,))
            agg = cur.fetchone()
            total_views = int(agg["total_views"] or 0)
            unique_users = int(agg["unique_users"] or 0)
            cur.execute("SELECT path, SUM(views) as views FROM path_counts WHERE site_id=%s GROUP BY path ORDER BY views DESC LIMIT 10", (site_id,))
            paths = cur.fetchall()
            return {
                "site_id": site_id,
                "date": None,
                "total_views": total_views,
                "unique_users": unique_users,
                "top_paths": [{"path": r["path"], "views": int(r["views"])} for r in paths]
            }
