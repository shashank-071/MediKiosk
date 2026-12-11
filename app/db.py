import hashlib
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def ident(prefix):
    return prefix + "-" + secrets.token_hex(6).upper()


def directory():
    path = Path(os.environ.get("DATA_DIR", ROOT / "data")).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


class Store:
    def __init__(self):
        url = os.environ.get("DATABASE_URL", "")
        self.postgres = bool(url)
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            self.conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=8)
        else:
            self.conn = sqlite3.connect(directory() / "hospital.sqlite3", timeout=20)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA busy_timeout=20000")

    def execute(self, sql, args=()):
        return self.conn.execute(sql.replace("?", "%s") if self.postgres else sql, args)

    def one(self, sql, args=()):
        row = self.execute(sql, args).fetchone()
        return dict(row) if row else None

    def all(self, sql, args=()):
        return [dict(row) for row in self.execute(sql, args)]

    def log(self, user, action, target):
        self.execute("INSERT INTO audit VALUES (?,?,?,?,?)",
                     (ident("A"), user, action, target, now()))


@contextmanager
def database():
    db = Store()
    try:
        yield db
        db.conn.commit()
    except BaseException:
        db.conn.rollback()
        raise
    finally:
        db.conn.close()


def migrate():
    with database() as db:
        if db.postgres:
            db.execute("SELECT pg_advisory_xact_lock(26047)")
        else:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY, sha TEXT NOT NULL)")
        for script in sorted((ROOT / "app/migrations").glob("*.sql")):
            source = script.read_text(encoding="utf-8")
            sha = hashlib.sha256(source.encode()).hexdigest()
            previous = db.one("SELECT sha FROM migrations WHERE name=?", (script.name,))
            if previous:
                if previous["sha"] != sha:
                    raise RuntimeError("Applied migration changed: " + script.name)
                continue
            for sql in source.split(";"):
                if sql.strip():
                    db.execute(sql)
            db.execute("INSERT INTO migrations VALUES (?,?)", (script.name, sha))

