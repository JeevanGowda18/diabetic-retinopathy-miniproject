"""Database migration helpers for offline-first sync support."""
from sqlalchemy import text

from app.db import db


def _column_exists(conn, table, column):
    """Check if a column exists in a SQLite table."""
    result = conn.execute(
        text("SELECT 1 FROM pragma_table_info(:t) WHERE name=:c"),
        {"t": table, "c": column}
    ).fetchone()
    return result is not None


def run_migrations():
    """Run database migrations for offline-first sync support.

    Adds sync-related columns to patients, screenings, and reports tables
    if they don't already exist. Safe to call multiple times.
    """
    with db.engine.connect() as conn:
        # Patient table migrations
        if _column_exists(conn, "patients", "id"):
            if not _column_exists(conn, "patients", "sync_status"):
                conn.execute(text(
                    "ALTER TABLE patients ADD COLUMN sync_status VARCHAR(20) DEFAULT 'synced' NOT NULL"
                ))
            if not _column_exists(conn, "patients", "synced_at"):
                conn.execute(text("ALTER TABLE patients ADD COLUMN synced_at DATETIME"))
            if not _column_exists(conn, "patients", "sync_error"):
                conn.execute(text("ALTER TABLE patients ADD COLUMN sync_error TEXT"))
            if not _column_exists(conn, "patients", "version"):
                conn.execute(text("ALTER TABLE patients ADD COLUMN version INTEGER DEFAULT 1"))
            if not _column_exists(conn, "patients", "remote_id"):
                conn.execute(text("ALTER TABLE patients ADD COLUMN remote_id VARCHAR(100)"))

        # Screening table migrations
        if _column_exists(conn, "screenings", "id"):
            if not _column_exists(conn, "screenings", "sync_status"):
                conn.execute(text(
                    "ALTER TABLE screenings ADD COLUMN sync_status VARCHAR(20) DEFAULT 'synced' NOT NULL"
                ))
            if not _column_exists(conn, "screenings", "synced_at"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN synced_at DATETIME"))
            if not _column_exists(conn, "screenings", "sync_error"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN sync_error TEXT"))
            if not _column_exists(conn, "screenings", "version"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN version INTEGER DEFAULT 1"))
            if not _column_exists(conn, "screenings", "remote_id"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN remote_id VARCHAR(100)"))

        # Report table migrations
        if _column_exists(conn, "reports", "id"):
            if not _column_exists(conn, "reports", "sync_status"):
                conn.execute(text(
                    "ALTER TABLE reports ADD COLUMN sync_status VARCHAR(20) DEFAULT 'synced' NOT NULL"
                ))
            if not _column_exists(conn, "reports", "synced_at"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN synced_at DATETIME"))
            if not _column_exists(conn, "reports", "sync_error"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN sync_error TEXT"))
            if not _column_exists(conn, "reports", "version"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN version INTEGER DEFAULT 1"))
            if not _column_exists(conn, "reports", "remote_id"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN remote_id VARCHAR(100)"))

        conn.commit()