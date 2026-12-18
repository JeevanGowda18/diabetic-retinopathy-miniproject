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


def _table_exists(conn, table):
    """Check if a table exists in the database."""
    result = conn.execute(
        text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:t"),
        {"t": table}
    ).fetchone()
    return result is not None


def run_migrations():
    """Run database migrations for offline-first sync support.

    Adds sync-related columns to patients, screenings, and reports tables
    if they don't already exist. Safe to call multiple times.

    Stage 4 adds the doctor-in-the-loop workflow columns to `doctor_reviews`
    and a `enhanced_image_path` column to `screenings`. Every statement is
    additive and guarded by an existence check, so running it repeatedly is
    harmless and no existing row is rewritten.
    """
    with db.engine.connect() as conn:
        # Patient table migrations
        if _column_exists(conn, "patients", "id"):
            if not _column_exists(conn, "patients", "sync_status"):
                conn.execute(text(
                    "ALTER TABLE patients ADD COLUMN sync_status VARCHAR(20) DEFAULT 'pending' NOT NULL"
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
                    "ALTER TABLE screenings ADD COLUMN sync_status VARCHAR(20) DEFAULT 'pending' NOT NULL"
                ))
            if not _column_exists(conn, "screenings", "synced_at"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN synced_at DATETIME"))
            if not _column_exists(conn, "screenings", "sync_error"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN sync_error TEXT"))
            if not _column_exists(conn, "screenings", "version"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN version INTEGER DEFAULT 1"))
            if not _column_exists(conn, "screenings", "remote_id"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN remote_id VARCHAR(100)"))
            # Stage 4: display-only enhanced retinal preview
            if not _column_exists(conn, "screenings", "enhanced_image_path"):
                conn.execute(text("ALTER TABLE screenings ADD COLUMN enhanced_image_path TEXT"))

        # Report table migrations
        if _column_exists(conn, "reports", "id"):
            if not _column_exists(conn, "reports", "sync_status"):
                conn.execute(text(
                    "ALTER TABLE reports ADD COLUMN sync_status VARCHAR(20) DEFAULT 'pending' NOT NULL"
                ))
            if not _column_exists(conn, "reports", "synced_at"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN synced_at DATETIME"))
            if not _column_exists(conn, "reports", "sync_error"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN sync_error TEXT"))
            if not _column_exists(conn, "reports", "version"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN version INTEGER DEFAULT 1"))
            if not _column_exists(conn, "reports", "remote_id"):
                conn.execute(text("ALTER TABLE reports ADD COLUMN remote_id VARCHAR(100)"))

        # Stage 4: doctor-in-the-loop workflow columns on doctor_reviews.
        # Existing rows keep their current values; the new columns start NULL
        # (or False) so no historical review is altered.
        if _column_exists(conn, "doctor_reviews", "id"):
            for column, ddl in (
                ("clinical_assessment", "TEXT"),
                ("doctor_grade", "INTEGER"),
                ("doctor_grade_label", "VARCHAR(50)"),
                ("ai_grade_confirmed", "BOOLEAN DEFAULT 0"),
                ("review_notes", "TEXT"),
                ("recapture_reason", "TEXT"),
                ("started_review_at", "DATETIME"),
                ("decided_at", "DATETIME"),
            ):
                if not _column_exists(conn, "doctor_reviews", column):
                    conn.execute(text(
                        f"ALTER TABLE doctor_reviews ADD COLUMN {column} {ddl}"
                    ))

        # Stage 5: screening notifications.
        # `db.create_all()` already creates the table for a fresh database;
        # this block makes the migration explicit and idempotent, and repairs
        # a database that has the table but is missing a column (e.g. after a
        # partial upgrade or a schema change).
        if not _table_exists(conn, "notifications"):
            db.metadata.tables["notifications"].create(bind=db.engine, checkfirst=True)
        else:
            for column, ddl in (
                ("type", "VARCHAR(50)"),
                ("title", "VARCHAR(200)"),
                ("description", "TEXT"),
                ("screening_id", "INTEGER"),
                ("patient_id", "INTEGER"),
                ("link", "VARCHAR(255)"),
                ("target_user_id", "INTEGER"),
                ("target_role", "VARCHAR(30)"),
                ("actor_name", "VARCHAR(200)"),
                ("dedupe_key", "VARCHAR(180)"),
                ("created_at", "DATETIME"),
                # Offline-first sync columns
                ("sync_status", "VARCHAR(20) DEFAULT 'pending' NOT NULL"),
                ("synced_at", "DATETIME"),
                ("sync_error", "TEXT"),
                ("version", "INTEGER DEFAULT 1"),
                ("remote_id", "VARCHAR(100)"),
            ):
                if not _column_exists(conn, "notifications", column):
                    conn.execute(text(
                        f"ALTER TABLE notifications ADD COLUMN {column} {ddl}"
                    ))
        if not _table_exists(conn, "notification_reads"):
            db.metadata.tables["notification_reads"].create(bind=db.engine, checkfirst=True)

        # Honest-sync correction: this deployment historically marked records
        # as 'synced' without ever uploading them anywhere. When no remote
        # endpoint is configured (SYNC_REMOTE_URL empty), a record cannot be
        # genuinely synced, so any 'synced' row is corrected back to 'pending'.
        # The statement is idempotent, and it is skipped entirely when a remote
        # IS configured so genuinely synchronized rows are never rewritten.
        from app.config import Config as _Config
        if not _Config.SYNC_REMOTE_URL:
            for table in ("patients", "screenings", "reports", "notifications"):
                if _table_exists(conn, table) and _column_exists(conn, table, "sync_status"):
                    conn.execute(text(
                        f"UPDATE {table} SET sync_status = 'pending', synced_at = NULL, "
                        f"sync_error = 'Corrected: never uploaded to a remote server.' "
                        f"WHERE sync_status = 'synced'"
                    ))

        conn.commit()