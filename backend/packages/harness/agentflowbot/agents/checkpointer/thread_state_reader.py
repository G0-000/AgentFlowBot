"""线程快照：把一条 checkpoint 收成三个键给前端/审计看。"""

from __future__ import annotations

from typing import Any


def _json_safe(value: Any) -> Any:
    """递归转成可 JSON 化的结构：dict/list 继续走，消息对象取 model_dump()。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    # LangChain 消息对象带 model_dump()（pydantic v2）；老版本只有 dict()
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return _json_safe(dump())
    dump = getattr(value, "dict", None)
    if callable(dump):
        return _json_safe(dump())
    return str(value)


def get_thread_state_snapshot(checkpoint: dict[str, Any] | None) -> dict[str, Any] | None:
    """把 checkpoint 字典收成三个键；传 None / 空 dict / 非 dict 都返回 None。

    为什么多加 isinstance 判断：
        01.4 接真 checkpointer 时，上游可能先递过来一个 StateSnapshot 对象而不是 dict。
        这个函数承诺「读失败不能让页面白屏」，所以宁可返回 None，也不能 .get() 崩掉。
    """
    if not isinstance(checkpoint, dict) or not checkpoint:
        return None
    return {
        "checkpoint_id": checkpoint.get("id"),
        "values": _json_safe(checkpoint.get("channel_values") or {}),
        "metadata": _json_safe(checkpoint.get("metadata") or {}),
    }
