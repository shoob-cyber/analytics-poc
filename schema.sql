-- schema.sql
-- Run this in your Postgres 'analytics' database

CREATE TABLE IF NOT EXISTS events (
  id BIGSERIAL PRIMARY KEY,
  site_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  path TEXT,
  user_id TEXT,
  timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
  ingested_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_events_site_date ON events(site_id, (date_trunc('day', timestamp)));

CREATE TABLE IF NOT EXISTS daily_stats (
  site_id TEXT NOT NULL,
  date DATE NOT NULL,
  total_views BIGINT DEFAULT 0,
  unique_users BIGINT DEFAULT 0,
  PRIMARY KEY (site_id, date)
);

CREATE TABLE IF NOT EXISTS path_counts (
  site_id TEXT NOT NULL,
  date DATE NOT NULL,
  path TEXT,
  views BIGINT DEFAULT 0,
  PRIMARY KEY (site_id, date, path)
);

CREATE TABLE IF NOT EXISTS daily_users (
  site_id TEXT NOT NULL,
  date DATE NOT NULL,
  user_id TEXT NOT NULL,
  PRIMARY KEY (site_id, date, user_id)
);
