# 文件：agentflowbot/persistence/chat_message_repositories.py
# 作用：把一个 thread（会话）的消息按到达顺序存进 SQLite，供回读、计数、删除。
# 设计要点：
#   - (thread_id, seq) 是主键：同一会话内 seq 单调递增，天然保证顺序，不需要时间戳排序。
#   - 连接和锁都在 persistence/db.py，这里不自己 connect；测试用 conn= 传自己的连接。
#   - SQLite 连接默认不允许跨线程使用，全局用 check_same_thread=False + 一把可重入锁保证串行。

"""消息表：一个 thread 里所有消息，按 seq 排好，可追加、可回读、可删。"""

from __future__ import annotations

import sqlite3
import time

from agentflowbot.persistence.db import db_connection_lock, get_db

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_messages (
    thread_id  TEXT    NOT NULL,
    seq        INTEGER NOT NULL,
    role       TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    created_at REAL    NOT NULL,
    PRIMARY KEY (thread_id, seq)
)
"""


def create_message_table(conn: sqlite3.Connection | None = None) -> None:
    """建消息表（已存在则跳过）。入口和测试都先调它。"""
    db = conn or get_db()
    db.execute(_SCHEMA)
    db.commit()


def _next_seq(db: sqlite3.Connection, thread_id: str) -> int:
    """取当前会话最大 seq 再 +1；空会话从 1 开始。调用方必须已持锁。"""
    row = db.execute(
        "SELECT COALESCE(MAX(seq), 0) FROM chat_messages WHERE thread_id = ?",
        (thread_id,),
    ).fetchone()
    return int(row[0]) + 1


def append_message(
    thread_id: str,
    role: str,
    content: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> int:
    """追加一条消息，返回它的 seq。role 由调用方保证合法。"""
    db = conn or get_db()
    with db_connection_lock():          # 算 seq 和插入必须在同一个临界区
        seq = _next_seq(db, thread_id)
        db.execute(
            "INSERT INTO chat_messages (thread_id, seq, role, content, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (thread_id, seq, role, content, time.time()),
        )
        db.commit()
    return seq


def list_messages(
    thread_id: str,
    limit: int | None = None,
    *,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    """按 seq 升序返回；给了 limit 就只取最后 limit 条，仍升序返回。"""
    db = conn or get_db()
    if limit is None:
        sql = (
            "SELECT seq, role, content, created_at FROM chat_messages"
            " WHERE thread_id = ? ORDER BY seq"
        )
        params: tuple = (thread_id,)
    else:
        # 内层倒序取最近 N 条，外层再排回来。SQLite 没有「取尾部 N 条」语法。
        sql = (
            "SELECT seq, role, content, created_at FROM ("
            "  SELECT seq, role, content, created_at FROM chat_messages"
            "  WHERE thread_id = ? ORDER BY seq DESC LIMIT ?"
            ") ORDER BY seq"
        )
        params = (thread_id, limit)
    rows = db.execute(sql, params).fetchall()
    return [dict(zip(("seq", "role", "content", "created_at"), row)) for row in rows]


def count_messages(thread_id: str, *, conn: sqlite3.Connection | None = None) -> int:
    """返回会话的消息条数。"""
    db = conn or get_db()
    row = db.execute(
        "SELECT COUNT(*) FROM chat_messages WHERE thread_id = ?",
        (thread_id,),
    ).fetchone()
    return int(row[0])


def delete_messages_for_session(
    thread_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> int:
    """删除整个会话的消息，返回删掉的行数。别的 thread 不受影响。"""
    db = conn or get_db()
    with db_connection_lock():
        cur = db.execute("DELETE FROM chat_messages WHERE thread_id = ?", (thread_id,))
        db.commit()
        return int(cur.rowcount)