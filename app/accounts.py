"""Google identity, opaque sessions, and legacy billing records."""

import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException, Request

OWNER_EMAIL = "xamoxm366@gmail.com"
DB_PATH = Path("data/accounts.sqlite3")


def configure(folder):
    global DB_PATH
    DB_PATH = folder / "accounts.sqlite3"
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL,
          paid_until INTEGER NOT NULL DEFAULT 0, customer TEXT, subscription TEXT);
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, uid TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY);
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "qr_paid_until" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN qr_paid_until INTEGER NOT NULL DEFAULT 0")


@contextmanager
def database():
    db = sqlite3.connect(DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def google_ready():
    return bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))


def register_google(claims):
    if claims.get("email_verified") is not True or not claims.get("sub") or not claims.get("email"):
        raise HTTPException(401, "Google must verify your email address.")
    uid = claims["sub"]
    email = claims["email"].strip().lower()
    with database() as db:
        db.execute(
            "INSERT INTO users(id,email,name) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name",
            (uid, email, claims.get("name", email)[:200]),
        )
    return uid


def new_session(uid):
    token = secrets.token_urlsafe(32)
    with database() as db:
        db.execute("DELETE FROM sessions WHERE expires < ?", (int(time.time()),))
        db.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), uid, int(time.time()) + 604800),
        )
    return token


def current(request: Request):
    token = request.session.get("token", "")
    if not token:
        return None
    with database() as db:
        row = db.execute(
            "SELECT users.* FROM sessions JOIN users ON users.id=sessions.uid WHERE token=? AND expires>?",
            (hashlib.sha256(token.encode()).hexdigest(), int(time.time())),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["owner"] = result["email"] == OWNER_EMAIL
    return result


def summary(user):
    if not user:
        return None
    return {k: user.get(k) for k in ("id", "email", "name", "owner")} | {
        "unlimited": True,
        "has_subscription": bool(user.get("subscription")),
    }
