"""消息仓储测试：thread 隔离、seq 连续、limit 取尾部、计数、按会话删。

约定：每个用例自己建一个 :memory: 库，用 conn= 传进去。
不走全局连接，所以测试可以和 CLI 同时跑；进程结束库自动消失。
"""

import sqlite3

from agentflowbot.persistence.chat_message_repositories import (
    append_message,
    count_messages,
    create_message_table,
    delete_messages_for_session,
    list_messages,
)


def _fresh_db() -> sqlite3.Connection:
    """每个用例一个独立内存库，数据不串。"""
    db = sqlite3.connect(":memory:")
    create_message_table(db)
    return db


def test_message_repository_is_scoped_by_thread():
    """thread 隔离：seq 按会话各自递增，删除只影响本会话。"""
    db = _fresh_db()
    assert append_message("a", "user", "one", conn=db) == 1  # 第一条 seq=1
    assert append_message("a", "assistant", "two", conn=db) == 2  # 同会话递增
    assert append_message("b", "user", "other", conn=db) == 1  # 另一会话重新从 1 开始
    assert [m["content"] for m in list_messages("a", conn=db)] == ["one", "two"]
    assert count_messages("a", conn=db) == 2
    assert delete_messages_for_session("a", conn=db) == 2  # 删 a 的两条
    assert list_messages("b", conn=db)[0]["content"] == "other"  # 删 a 不动 b


def test_limit_keeps_ascending_order():
    """limit 取「最后 N 条」，返回顺序仍必须升序。"""
    db = _fresh_db()
    for i in range(1, 4):
        append_message("t", "user", f"m{i}", conn=db)
    rows = list_messages("t", limit=2, conn=db)
    assert [r["seq"] for r in rows] == [2, 3]  # 是 2、3，不是 1、2
    assert [r["seq"] for r in rows] == sorted(r["seq"] for r in rows)  # 仍升序
