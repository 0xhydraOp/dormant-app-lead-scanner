"""SQLite persistence for scanned apps and exported leads."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from modules.models import AppRecord


def init_db(db_path: Path) -> sqlite3.Connection:
    """Initialize and return a SQLite connection."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS developers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            developer_name TEXT NOT NULL,
            email TEXT,
            website TEXT,
            website_status TEXT,
            score INTEGER DEFAULT 0,
            UNIQUE(developer_name, email)
        );

        CREATE TABLE IF NOT EXISTS apps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_name TEXT UNIQUE NOT NULL,
            app_name TEXT,
            installs INTEGER,
            installs_text TEXT,
            updated TEXT,
            category TEXT,
            rating REAL,
            reviews INTEGER,
            developer_id INTEGER,
            app_url TEXT,
            score INTEGER DEFAULT 0,
            lead_reasons TEXT,
            risk_flags TEXT,
            FOREIGN KEY(developer_id) REFERENCES developers(id)
        );
        """
    )
    return conn


def upsert_records(conn: sqlite3.Connection, records: list[AppRecord]) -> None:
    """Insert or update developers and apps."""
    for record in records:
        conn.execute(
            """
            INSERT INTO developers (developer_name, email, website, website_status, score)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(developer_name, email) DO UPDATE SET
                website=excluded.website,
                website_status=excluded.website_status,
                score=MAX(developers.score, excluded.score)
            """,
            (
                record.developer_name,
                record.developer_email,
                record.developer_website,
                record.website_status,
                record.score,
            ),
        )
        developer_id = conn.execute(
            "SELECT id FROM developers WHERE developer_name = ? AND email = ?",
            (record.developer_name, record.developer_email),
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO apps (
                package_name, app_name, installs, installs_text, updated, category, rating,
                reviews, developer_id, app_url, score, lead_reasons, risk_flags
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(package_name) DO UPDATE SET
                app_name=excluded.app_name,
                installs=excluded.installs,
                installs_text=excluded.installs_text,
                updated=excluded.updated,
                category=excluded.category,
                rating=excluded.rating,
                reviews=excluded.reviews,
                developer_id=excluded.developer_id,
                app_url=excluded.app_url,
                score=excluded.score,
                lead_reasons=excluded.lead_reasons,
                risk_flags=excluded.risk_flags
            """,
            (
                record.package_name,
                record.app_name,
                record.installs,
                record.installs_text,
                record.last_updated,
                record.category,
                record.rating,
                record.reviews,
                developer_id,
                record.app_url,
                record.score,
                ";".join(record.lead_reasons),
                ";".join(record.risk_flags),
            ),
        )
    conn.commit()
