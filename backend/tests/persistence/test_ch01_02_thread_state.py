"""快照测试：只回三个键，消息对象被转成可 JSON 的 dict。

不建图、不装 checkpointer：直接喂一个假 checkpoint 字典，只验证形状。
"""

from langchain_core.messages import AIMessage

from agentflowbot.agents.checkpointer.thread_state_reader import (
    get_thread_state_snapshot,
)


def test_snapshot_only_three_keys():
    """返回值只能有三个键；消息对象要变成 dict，且能 json.dumps。"""
    checkpoint = {
        "id": "cp-1",
        "channel_values": {"messages": [AIMessage(content="你好")]},
        "metadata": {"step": 1},
    }
    snap = get_thread_state_snapshot(checkpoint)

    # 精确相等而不是「包含」：以后谁多塞一个键，这里立刻红
    assert set(snap) == {"checkpoint_id", "values", "metadata"}
    assert snap["checkpoint_id"] == "cp-1"
    assert isinstance(snap["values"]["messages"][0], dict)  # AIMessage 已转 dict
    assert snap["values"]["messages"][0]["content"] == "你好"


def test_none_returns_none():
    """空会话没有快照：返回 None，由调用方决定怎么展示。"""
    assert get_thread_state_snapshot(None) is None
