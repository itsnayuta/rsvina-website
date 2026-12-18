"""Persist inquiries and acknowledge deliveries in SQLite."""

import json
import os
import sqlite3
from contextlib import closing
from uuid import UUID

DATABASE = os.environ.get("RSVINA_INQUIRY_DB", "/data/inquiries.sqlite3")


def open_database():
    database = sqlite3.connect(DATABASE)
    database.row_factory = sqlite3.Row
    return database


def initialize():
    with closing(open_database()) as database:
        database.execute(
            """CREATE TABLE IF NOT EXISTS inquiries (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                delivered_at TEXT
            )"""
        )


def store_inquiry(identifier, inquiry):
    payload = json.dumps(inquiry, ensure_ascii=True)
    with closing(open_database()) as database, database:
        database.execute(
            "INSERT INTO inquiries (id, payload) VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
            (identifier, payload),
        )
        existing = database.execute("SELECT payload FROM inquiries WHERE id = ?", (identifier,)).fetchone()
        return existing["payload"] == payload


def pending_inquiries():
    with closing(open_database()) as database:
        rows = database.execute(
            "SELECT id, payload, created_at FROM inquiries WHERE delivered_at IS NULL ORDER BY created_at, rowid LIMIT 5"
        ).fetchall()
    return [dict(row) for row in rows]


def mark_delivered(identifier):
    with closing(open_database()) as database, database:
        database.execute(
            "UPDATE inquiries SET delivered_at = CURRENT_TIMESTAMP WHERE id = ?", (UUID(identifier).hex,)
        )
