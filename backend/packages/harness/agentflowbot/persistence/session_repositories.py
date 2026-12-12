"""会话表：一个 thread 一行，管标题和最后活跃时间。"""

from __future__ import annotations

import sqlite3
import time

from agentflowbot.persistence.db import db_connection_lock, get_db

# 标题最长 40 字：侧栏一行放得下，更长的留给会话详情。
TITLE_MAX_LEN = 40

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    thread_id  TEXT PRIMARY KEY,
    title      TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
)
"""


def create_session_table(conn: sqlite3.Connection | None = None) -> None:
    """建会话表（已存在则跳过）。"""
    db = conn or get_db()
    db.execute(_SCHEMA)
    db.commit()


def clip_title(text: str | None) -> str:
    """把用户第一句话裁成标题：去首尾空白、压掉换行、截到 40 字。"""
    raw = " ".join(str(text or "").split())
    return raw[:TITLE_MAX_LEN]


def upsert_session_row(
    thread_id: str,
    *,
    title: str | None = None,
    conn: sqlite3.Connection | None = None,
) -> None:
    """有则更新、无则新建；标题只在原本为空时才写。"""
    db = conn or get_db()
    now = time.time()
    clipped = clip_title(title) if title else ""
    with db_connection_lock():
        row = db.execute(
            "SELECT title FROM sessions WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
        if row is None:
            # 新会话：标题空就存空串，创建时间和更新时间都是现在
            db.execute(
                "INSERT INTO sessions (thread_id, title, created_at, updated_at)"
                " VALUES (?, ?, ?, ?)",
                (thread_id, clipped, now, now),
            )
        else:
            # 关键一行：旧标题非空就永远保留，只有旧标题是空的时候才补写
            new_title = row[0] if row[0] else clipped
            db.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE thread_id = ?",
                (new_title, now, thread_id),
            )
        db.commit()


def list_sessions_for_ui(
    *,
    limit: int = 20,
    offset: int = 0,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    """会话列表：最近活跃的在前。"""
    db = conn or get_db()
    rows = db.execute(
        "SELECT thread_id, title, created_at, updated_at FROM sessions"
        " ORDER BY updated_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [
        dict(zip(("thread_id", "title", "created_at", "updated_at"), row))
        for row in rows
    ]
