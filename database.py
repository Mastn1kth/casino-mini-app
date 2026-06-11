import sqlite3
import threading
import time
from pathlib import Path

from config import settings


_local = threading.local()
_db_lock = threading.Lock()


def _get_db() -> sqlite3.Connection:
    if not hasattr(_local, "conn") or _local.conn is None:
        Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
        _local.conn = sqlite3.connect(settings.db_path)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA busy_timeout=5000")
    return _local.conn


def close_db():
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None


def init_db():
    with _db_lock:
        db = _get_db()
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT UNIQUE NOT NULL,
                username    TEXT DEFAULT '',
                avatar      TEXT DEFAULT '',
                balance     INTEGER NOT NULL DEFAULT 1000,
                created_at  INTEGER NOT NULL,
                last_seen   INTEGER NOT NULL,
                is_admin    INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                kind        TEXT NOT NULL,
                text        TEXT NOT NULL,
                amount      INTEGER DEFAULT 0,
                game        TEXT,
                balance     INTEGER DEFAULT 0,
                seed        TEXT,
                created_at  INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS seeds (
                user_id     TEXT NOT NULL,
                server_seed TEXT NOT NULL,
                client_seed TEXT NOT NULL DEFAULT '',
                nonce       INTEGER DEFAULT 0,
                is_active   INTEGER DEFAULT 1,
                created_at  INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);
            CREATE INDEX IF NOT EXISTS idx_events_time  ON events(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_seeds_user   ON seeds(user_id);
        """)
        db.commit()


def get_user(user_id: str) -> dict | None:
    row = _get_db().execute(
        "SELECT * FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def create_user(user_id: str, username: str = "") -> dict:
    now = int(time.time())
    db = _get_db()
    db.execute(
        """INSERT OR IGNORE INTO users (user_id, username, balance, created_at, last_seen)
           VALUES (?, ?, ?, ?, ?)""",
        (user_id, username, settings.start_balance, now, now),
    )
    db.commit()
    return get_user(user_id)


def debit_balance(user_id: str, amount: int) -> int | None:
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise ValueError("Debit amount must be a positive integer")
    db = _get_db()
    with _db_lock:
        cursor = db.execute(
            """UPDATE users
               SET balance = balance - ?, last_seen = ?
               WHERE user_id = ? AND balance >= ?""",
            (amount, int(time.time()), user_id, amount),
        )
        if cursor.rowcount != 1:
            db.rollback()
            return None
        row = db.execute(
            "SELECT balance FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        db.commit()
    return row["balance"] if row else None


def credit_balance(user_id: str, amount: int) -> int:
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
        raise ValueError("Credit amount must be a non-negative integer")
    db = _get_db()
    with _db_lock:
        db.execute(
            """UPDATE users
               SET balance = MIN(balance + ?, ?), last_seen = ?
               WHERE user_id = ?""",
            (amount, settings.max_balance, int(time.time()), user_id),
        )
        row = db.execute(
            "SELECT balance FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        db.commit()
    return row["balance"] if row else 0


def add_event(user_id: str, kind: str, text: str, amount: int = 0, game: str | None = None, seed: str | None = None):
    now = int(time.time())
    row = _get_db().execute(
        "SELECT balance FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    bal = row["balance"] if row else 0
    _get_db().execute(
        """INSERT INTO events (user_id, kind, text, amount, game, balance, seed, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, kind, text, amount, game, bal, seed, now),
    )
    _get_db().commit()


def get_events(user_id: str, limit: int = 30) -> list[dict]:
    rows = _get_db().execute(
        "SELECT * FROM events WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def get_seed(user_id: str) -> dict | None:
    row = _get_db().execute(
        "SELECT * FROM seeds WHERE user_id = ? AND is_active = 1 ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_last_revealed_seed(user_id: str) -> dict | None:
    row = _get_db().execute(
        """SELECT * FROM seeds
           WHERE user_id = ? AND is_active = 0
           ORDER BY created_at DESC, rowid DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def rotate_seed(user_id: str, server_seed: str, client_seed: str = "") -> dict | None:
    db = _get_db()
    with _db_lock:
        previous = db.execute(
            """SELECT * FROM seeds
               WHERE user_id = ? AND is_active = 1
               ORDER BY created_at DESC, rowid DESC LIMIT 1""",
            (user_id,),
        ).fetchone()
        db.execute("UPDATE seeds SET is_active = 0 WHERE user_id = ?", (user_id,))
        db.execute(
            """INSERT INTO seeds
               (user_id, server_seed, client_seed, nonce, created_at)
               VALUES (?, ?, ?, 0, ?)""",
            (user_id, server_seed, client_seed, int(time.time())),
        )
        db.commit()
    return dict(previous) if previous else None


def increment_nonce(user_id: str):
    db = _get_db()
    db.execute("UPDATE seeds SET nonce = nonce + 1 WHERE user_id = ? AND is_active = 1", (user_id,))
    db.commit()


def get_leaderboard(limit: int = 10) -> list[dict]:
    rows = _get_db().execute(
        "SELECT user_id, username, balance FROM users ORDER BY balance DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_all_history(game: str | None = None, limit: int = 50) -> list[dict]:
    db = _get_db()
    if game:
        rows = db.execute(
            "SELECT * FROM events WHERE game = ? ORDER BY created_at DESC LIMIT ?",
            (game, limit),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM events WHERE kind = 'game' ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
