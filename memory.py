"""Tiny local memory: facts Dot should remember, plus a record of what it already notified you about."""
import sqlite3
from datetime import datetime

import config


def _conn():
    con = sqlite3.connect(str(config.DB_FILE))
    con.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY AUTOINCREMENT, fact TEXT NOT NULL, created TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS notified (key TEXT PRIMARY KEY, at TEXT NOT NULL)")
    return con


def add_fact(fact: str) -> int:
    with _conn() as con:
        cur = con.execute("INSERT INTO facts (fact, created) VALUES (?, ?)", (fact.strip(), datetime.now().isoformat()))
        return cur.lastrowid


def list_facts():
    with _conn() as con:
        return con.execute("SELECT id, fact FROM facts ORDER BY id").fetchall()


def delete_fact(fact_id: int) -> bool:
    with _conn() as con:
        cur = con.execute("DELETE FROM facts WHERE id = ?", (int(fact_id),))
        return cur.rowcount > 0


def was_notified(key: str) -> bool:
    with _conn() as con:
        return con.execute("SELECT 1 FROM notified WHERE key = ?", (key,)).fetchone() is not None


def mark_notified(key: str) -> None:
    with _conn() as con:
        con.execute("INSERT OR IGNORE INTO notified (key, at) VALUES (?, ?)", (key, datetime.now().isoformat()))
