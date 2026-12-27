"""SQLite storage layer (parameterized queries only)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','analyst','viewer')),
  password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token_digest TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
  created_at TEXT NOT NULL, expires_at TEXT);
CREATE TABLE IF NOT EXISTS transactions(
  id INTEGER PRIMARY KEY, tx_ref TEXT UNIQUE NOT NULL, account_ref TEXT NOT NULL,
  amount_ghs REAL NOT NULL, tx_type TEXT NOT NULL, hour INTEGER NOT NULL,
  beneficiary_new INTEGER NOT NULL DEFAULT 0, device_new INTEGER NOT NULL DEFAULT 0,
  account_age_days INTEGER NOT NULL DEFAULT 365, velocity_last_hour INTEGER NOT NULL DEFAULT 0,
  risk_score INTEGER NOT NULL, risk_band TEXT NOT NULL, flagged INTEGER NOT NULL DEFAULT 0,
  rule_hits TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cases(
  id INTEGER PRIMARY KEY, transaction_id INTEGER NOT NULL REFERENCES transactions(id),
  status TEXT NOT NULL DEFAULT 'OPEN', assignee TEXT,
  decision TEXT, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL,
  target TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
"""


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def expiry_timestamp(ttl_seconds: int) -> str:
    return (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
    if "expires_at" not in columns:  # migrate pre-remediation databases
        conn.execute("ALTER TABLE sessions ADD COLUMN expires_at TEXT")
    return conn


def audit(conn: sqlite3.Connection, actor: str, action: str, target: str = "", detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log(actor, action, target, detail, created_at) VALUES (?, ?, ?, ?, ?)",
        (actor, action, target, detail, utc_now()),
    )
    conn.commit()
