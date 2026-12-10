# 文件：agentflowbot/persistence/db.py
# 作用：全局唯一的连接 + 一把写锁。所有仓储都从这里拿连接，不自己 new 连接。
# 为什么是文件库而不是 :memory:：
#   CLI 跑一次就退出，内存库随进程消失，`ask` 写完 `history` 就读不到。
#   测试里用 :memory: 是因为测试在同一个进程内，并且自己 connect 后传 conn=，不走本文件。

import os
import sqlite3
import threading
from pathlib import Path

# 一把锁管全进程的写操作；可重入，所以 append 里再调 delete 不会自己锁死。
_lock = threading.RLock()
# 懒连接：导入本模块时不建库，第一次 get_db() 才真正连。
_db: sqlite3.Connection | None = None


def _db_path() -> Path:
    """算出库文件路径，但不创建它。

    优先级：AGENTFLOWBOT_DB_PATH（直接指定文件）
          → AGENTFLOWBOT_DATA_DIR（指定目录，文件名固定）
          → ~/.agentflowbot/agentflowbot.db（默认，不写进仓库）
    """
    raw = os.getenv("AGENTFLOWBOT_DB_PATH")
    if raw:
        return Path(raw).expanduser()
    base = os.getenv("AGENTFLOWBOT_DATA_DIR")
    root = Path(base).expanduser() if base else Path.home() / ".agentflowbot"
    return root / "agentflowbot.db"


def get_db() -> sqlite3.Connection:
    """返回全局连接；第一次调用时才建目录、建文件。"""
    global _db
    if _db is None:
        with _lock:
            if _db is None:  # 双检：两个线程同时进来，只有一个建连接
                path = _db_path()
                path.parent.mkdir(parents=True, exist_ok=True)
                # check_same_thread=False：允许别的线程拿这个连接，
                # 串行化靠 db_connection_lock()，不靠 sqlite 的连接级检查。
                _db = sqlite3.connect(path, check_same_thread=False)
    return _db


def db_connection_lock() -> threading.RLock:
    """返回全局写锁。凡「先读再写」的操作都要在锁内完成。"""
    return _lock


def close_db() -> None:
    """关闭全局连接并清空缓存。测试收尾和进程退出时用。"""
    global _db
    with _lock:
        if _db is not None:
            _db.close()
            _db = None
