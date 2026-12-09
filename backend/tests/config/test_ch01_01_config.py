"""01.1 配置与模型调用的验收测试。

六个用例只守两件事：
1. yaml 能不能稳稳读成 AppConfig（含空文件这种边角）
2. 工厂能不能按 vendor 分派到对的对象，出错时会不会明确报错

全部用 tmp_path 造临时 yaml，不碰仓库里那份 config.yaml，
所以任何人在任何机器上跑，结果都一样。
"""

from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agentflowbot.config.app_config import load_app_config
from agentflowbot.models.factory import StubChatModel, create_chat_model


def _write(tmp_path: Path, text: str) -> str:
    """把一段 yaml 文本写进临时目录，返回路径字符串。

    load_app_config 接受 str | Path | None，这里给 str，
    是为了顺带覆盖「显式传参」这一级查找。
    """
    p = tmp_path / "config.yaml"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_load_yaml(tmp_path):
    """正常 yaml → AppConfig，条目名读对。"""
    cfg = load_app_config(_write(tmp_path, "models:\n  - name: offline\n    model: offline\n    vendor: stub\n"))
    assert cfg.models[0].name == "offline"


def test_stub_route(tmp_path):
    """vendor=stub 时分派到替身，且替身能真的 invoke 出 AIMessage。"""
    cfg = load_app_config(_write(tmp_path, "models:\n  - {name: a, model: m, vendor: stub}\n"))
    model = create_chat_model(config=cfg)
    # 断言类型：确保工厂没走成真 SDK（也就不会偷偷要密钥）。
    assert isinstance(model, StubChatModel)
    # 断言行为：签名与真模型一致，返回 AIMessage 而不是 str。
    assert isinstance(model.invoke([HumanMessage(content="hi")]), AIMessage)


def test_fixed_output(tmp_path):
    """fixed_output 给了就原样返回；空消息列表也不能崩。"""
    assert StubChatModel(fixed_output="pong").invoke([]).content == "pong"


def test_unknown_vendor(tmp_path):
    """vendor 写错要明确报错，不许静默回退到 stub。"""
    cfg = load_app_config(_write(tmp_path, "models:\n  - {name: a, model: m, vendor: xxx}\n"))
    with pytest.raises(RuntimeError):
        create_chat_model(config=cfg)


def test_empty_file(tmp_path):
    """空 yaml（safe_load 返回 None）走 or {} 兜底，得到空清单而不是崩溃。"""
    assert load_app_config(_write(tmp_path, "")).models == []


def test_primary_not_found(tmp_path):
    """primary_model 指向不存在的条目时抛 StopIteration。

    这一条是刻意的：本章不包装成友好报错，
    让「配置写错」在测试里长得和「调用失败」明显不同。
    """
    text = "primary_model: nope\nmodels:\n  - {name: a, model: m, vendor: stub}\n"
    cfg = load_app_config(_write(tmp_path, text))
    with pytest.raises(StopIteration):
        create_chat_model(config=cfg)
