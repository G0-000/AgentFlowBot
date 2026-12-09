"""01.1 主入口的验收测试。

测试文件只能证明「函数返回对」；这一组证明「从命令行进来也对」：
参数解析、退出码、stdout/stderr 归属，都是使用者真正会碰到的行为。
"""

from pathlib import Path

import pytest

from agentflowbot.cli.main import main


def _write(tmp_path: Path, text: str) -> str:
    p = tmp_path / "config.yaml"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_ask_stub_prints_echo(tmp_path, capsys):
    """stub 条目下一问一答：退出码 0，stdout 是回显内容。"""
    cfg = _write(tmp_path, "models:\n  - {name: s, model: m, vendor: stub}\n")
    code = main(["ask", "你好", "--config", cfg])
    out = capsys.readouterr().out
    assert code == 0
    assert "echo: 你好" in out


def test_ask_with_model_flag(tmp_path, capsys):
    """--model 指定条目时，工厂走的是那个条目，不是 primary_model。"""
    text = "primary_model: a\nmodels:\n  - {name: a, model: m, vendor: xxx}\n  - {name: b, model: m, vendor: stub}\n"
    cfg = _write(tmp_path, text)
    code = main(["ask", "hi", "--model", "b", "--config", cfg])
    assert code == 0
    assert "echo: hi" in capsys.readouterr().out


def test_ask_bad_vendor_returns_1(tmp_path, capsys):
    """vendor 写错：退出码 1，错误进 stderr，不抛栈。"""
    cfg = _write(tmp_path, "models:\n  - {name: a, model: m, vendor: xxx}\n")
    code = main(["ask", "hi", "--config", cfg])
    err = capsys.readouterr().err
    assert code == 1
    assert "错误" in err


def test_ask_missing_config_returns_1(tmp_path, capsys):
    """配置文件不存在：退出码 1，提示路径，不抛栈。"""
    code = main(["ask", "hi", "--config", str(tmp_path / "nope.yaml")])
    err = capsys.readouterr().err
    assert code == 1
    assert "配置" in err


def test_no_subcommand_exits_nonzero(capsys):
    """不给子命令时 argparse 直接报错退出，返回码 2。"""
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2
