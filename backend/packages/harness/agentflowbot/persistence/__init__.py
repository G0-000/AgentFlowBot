"""持久化包的总入口：建表函数 + 常用仓储函数统一从这里导出。

为什么要有 init_schema()：
    CLI 的 ask 和 history 谁先跑，都不该依赖对方先建表。
    入口调一次 init_schema()，两张表就都在了；CREATE TABLE IF NOT EXISTS 可重复调用。

为什么不把建表塞进 db.get_db()：
    表结构属于仓储，不属于连接。连接只管「连哪个库」，谁加表谁写 SQL。
"""

from agentflowbot.persistence.chat_message_repositories import (
    append_message,
    count_messages,
    create_message_table,
    delete_messages_for_session,
    list_messages,
)
from agentflowbot.persistence.db import close_db, db_connection_lock, get_db
from agentflowbot.persistence.session_repositories import (
    create_session_table,
    list_sessions_for_ui,
    upsert_session_row,
)

__all__ = [
    "append_message",
    "close_db",
    "count_messages",
    "create_message_table",
    "create_session_table",
    "db_connection_lock",
    "delete_messages_for_session",
    "get_db",
    "init_schema",
    "list_messages",
    "list_sessions_for_ui",
    "upsert_session_row",
]


def init_schema() -> None:
    """建齐本章所有表。可重复调用。"""
    create_message_table()
    create_session_table()
