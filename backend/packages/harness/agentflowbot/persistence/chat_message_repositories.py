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


def append_message(
    thread_id: str,
    role: str,
    content: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> int:
    """追加一条消息，返回它的 seq。role 由调用方保证合法。

    为什么「算 seq」和「插入」必须写成同一条 SQL：
        先 SELECT MAX(seq) 再 INSERT 是两步。进程内靠 _lock 串行没问题，
        但另一个进程（另开一个终端跑 CLI）可能在同一瞬间读到同一个 MAX，
        两条消息抢同一个 (thread_id, seq) → IntegrityError，其中一条直接丢失。
        实测 10 进程 × 40 条会丢 8 条。
        INSERT ... SELECT ... RETURNING seq 是一条语句，SQLite 把它当成一个
        隐式写事务，跨进程自然排队，不会撞主键。
        EvoFlow 的等价做法是 run_db_transaction() 里的 BEGIN IMMEDIATE + 忙等重试；
        本章只有单条语句，不需要重试循环。

    RETURNING 需要 SQLite ≥ 3.35（本机 3.53.1，Python 3.12 自带即可）。
    """
    db = conn or get_db()
    with db_connection_lock():          # 进程内串行：别让两个线程同时碰这条连接
        row = db.execute(
            "INSERT INTO chat_messages (thread_id, seq, role, content, created_at)"
            " SELECT ?, COALESCE(MAX(seq), 0) + 1, ?, ?, ?"
            " FROM chat_messages WHERE thread_id = ?"
            " RETURNING seq",           # 直接把刚落库的 seq 取回，省掉第二次查询
            (thread_id, role, content, time.time(), thread_id),
        ).fetchone()
        db.commit()
    return int(row[0])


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
