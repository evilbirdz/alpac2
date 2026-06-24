import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "c2.db"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            id          TEXT PRIMARY KEY,
            hostname    TEXT NOT NULL,
            os          TEXT NOT NULL,
            user        TEXT NOT NULL,
            ip          TEXT NOT NULL,
            architecture TEXT DEFAULT 'unknown',
            connected_at TEXT NOT NULL,
            last_heartbeat TEXT,
            status      TEXT DEFAULT 'offline',
            pivot_id    TEXT
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id           TEXT PRIMARY KEY,
            session_id   TEXT NOT NULL,
            command      TEXT NOT NULL,
            status       TEXT DEFAULT 'pending',
            sent_at      TEXT NOT NULL,
            executed_at  TEXT,
            completed_at TEXT,
            output       TEXT,
            error        TEXT,
            retry_count  INTEGER DEFAULT 0,
            tab_id       TEXT DEFAULT 'main',
            cwd          TEXT DEFAULT '',
            result_cwd   TEXT DEFAULT '',
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        );

        CREATE TABLE IF NOT EXISTS tab_states (
            session_id  TEXT NOT NULL,
            tab_id      TEXT NOT NULL DEFAULT 'main',
            cwd         TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (session_id, tab_id)
        );

        CREATE INDEX IF NOT EXISTS idx_tasks_session ON tasks(session_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_status  ON tasks(status);
    """)

    # Migrate existing installations
    for col, definition in [
        ("tab_id",     "TEXT DEFAULT 'main'"),
        ("cwd",        "TEXT DEFAULT ''"),
        ("result_cwd", "TEXT DEFAULT ''"),
    ]:
        try:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {col} {definition}")
        except Exception:
            pass

    conn.commit()
    conn.close()


def dict_from_row(row) -> dict:
    return dict(row) if row else None
