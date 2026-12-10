# 文件：backend/tests/persistence/test_ch01_02_messages.py
# 验证点：消息按 thread 隔离、seq 连续、limit 取最后 N 条、计数与整会话删除。
import sqlite3

from agentflowbot.persistence.chat_message_repositories import (
    append_message,
    count_messages,
    create_message_table,
    delete_messages_for_session,
    list_messages,
)


def test_message_repository_is_scoped_by_thread():
    db = sqlite3.connect(":memory:")     # 每个测试自己的临时库，互不影响
    create_message_table(db)
    assert append_message("a", "user", "one", conn=db) == 1       # 第一条 seq=1
    assert append_message("a", "assistant", "two", conn=db) == 2  # 同会话递增
    assert append_message("b", "user", "other", conn=db) == 1     # 另一会话从 1 开始 → 按 thread 隔离
    assert [m["content"] for m in list_messages("a", conn=db)] == ["one", "two"]  # 升序
    assert [m["content"] for m in list_messages("a", limit=1, conn=db)] == ["two"]  # limit 取最后一条
    assert count_messages("a", conn=db) == 2
    assert delete_messages_for_session("a", conn=db) == 2         # 删 a 不影响 b
    assert list_messages("b", conn=db)[0]["content"] == "other"