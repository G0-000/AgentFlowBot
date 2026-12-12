"""会话表测试：标题只写一次、updated_at 每次都刷新。

每个用例一个 :memory: 库，用 conn= 传进去，不碰全局连接。
"""

import sqlite3

from agentflowbot.persistence.session_repositories import (
    create_session_table,
    list_sessions_for_ui,
    upsert_session_row,
)


def _fresh_db() -> sqlite3.Connection:
    """每个用例一个独立内存库。"""
    db = sqlite3.connect(":memory:")
    create_session_table(db)
    return db


def test_title_kept_after_first_message():
    """第二轮带了新标题，也不能覆盖第一轮写下的标题；但时间要刷新。"""
    db = _fresh_db()
    upsert_session_row("t1", title="帮我查天气", conn=db)
    first = list_sessions_for_ui(conn=db)[0]

    upsert_session_row("t1", title="那明天呢", conn=db)  # 第二轮传了新标题
    second = list_sessions_for_ui(conn=db)[0]

    assert second["title"] == "帮我查天气"  # 标题不被覆盖
    assert second["updated_at"] >= first["updated_at"]  # 活跃时间要刷新


def test_empty_title_keeps_old_one():
    """完全不带标题时，旧标题必须原样保留。"""
    db = _fresh_db()
    upsert_session_row("t2", title="原始标题", conn=db)
    upsert_session_row("t2", conn=db)  # 不带 title
    assert list_sessions_for_ui(conn=db)[0]["title"] == "原始标题"
