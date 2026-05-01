import sqlite3
from pathlib import Path

DB_PATH = Path("career.db")


def get_connection(path: str | Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    create_schema(conn)
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id           TEXT PRIMARY KEY,
            title        TEXT NOT NULL,
            company      TEXT NOT NULL,
            location     TEXT,
            remote       BOOLEAN,
            salary_min   INTEGER,
            salary_max   INTEGER,
            seniority    TEXT,
            description  TEXT NOT NULL,
            posted_at    DATE,
            source       TEXT NOT NULL,
            url          TEXT,
            status       TEXT NOT NULL DEFAULT 'new',
            embedding    BLOB,
            fit_score    INTEGER,
            last_fetched DATE NOT NULL
        )
    """)
    conn.commit()
    _migrate_schema(conn)


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """Add columns introduced after initial schema, safe to run on existing DBs."""
    existing = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    if "url" not in existing:
        conn.execute("ALTER TABLE jobs ADD COLUMN url TEXT")
    if "status" not in existing:
        conn.execute("ALTER TABLE jobs ADD COLUMN status TEXT NOT NULL DEFAULT 'new'")
    conn.commit()


def upsert_job(conn: sqlite3.Connection, job: dict) -> None:
    conn.execute("""
        INSERT INTO jobs (id, title, company, location, remote, salary_min, salary_max,
                          seniority, description, posted_at, source, url, embedding,
                          fit_score, last_fetched)
        VALUES (:id, :title, :company, :location, :remote, :salary_min, :salary_max,
                :seniority, :description, :posted_at, :source, :url, :embedding,
                :fit_score, :last_fetched)
        ON CONFLICT(id) DO UPDATE SET
            title=excluded.title,
            company=excluded.company,
            location=excluded.location,
            remote=excluded.remote,
            salary_min=excluded.salary_min,
            salary_max=excluded.salary_max,
            seniority=excluded.seniority,
            description=excluded.description,
            posted_at=excluded.posted_at,
            source=excluded.source,
            url=excluded.url,
            embedding=excluded.embedding,
            last_fetched=excluded.last_fetched
    """, job)
    conn.commit()


def get_job_by_rowid(conn: sqlite3.Connection, rowid: int) -> dict | None:
    row = conn.execute(
        "SELECT rowid, * FROM jobs WHERE rowid = ?", (rowid,)
    ).fetchone()
    return dict(row) if row else None


def get_all_jobs(conn: sqlite3.Connection, include_dismissed: bool = False) -> list[dict]:
    if include_dismissed:
        rows = conn.execute(
            "SELECT rowid, * FROM jobs ORDER BY fit_score DESC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT rowid, * FROM jobs WHERE status != 'dismissed' ORDER BY fit_score DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def update_job_score(conn: sqlite3.Connection, job_id: str, fit_score: int) -> None:
    conn.execute("UPDATE jobs SET fit_score = ? WHERE id = ?", (fit_score, job_id))
    conn.commit()


def update_job_embedding(conn: sqlite3.Connection, job_id: str, embedding: bytes) -> None:
    conn.execute("UPDATE jobs SET embedding = ? WHERE id = ?", (embedding, job_id))
    conn.commit()


def update_job_status(conn: sqlite3.Connection, job_id: str, status: str) -> None:
    conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
    conn.commit()


def drop_stale_jobs(conn: sqlite3.Connection, days: int = 30) -> int:
    result = conn.execute(
        "DELETE FROM jobs WHERE last_fetched < date('now', ? || ' days')",
        (f"-{days}",)
    )
    conn.commit()
    return result.rowcount
