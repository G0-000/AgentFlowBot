"""命令行入口：把「读配置 → 造模型 → 问一句 → 打印答案」连成一条命令。

这是 01.1 的主入口。之前只能跑测试文件，看到的是断言全部通过；
从这里开始，你能像用一个真程序那样给它一句话，看它回什么。

用法：
    agentflowbot ask "你好"                          # 装好脚本后
    python -m agentflowbot ask "你好"                # 不装脚本也能跑
    agentflowbot ask "你好" --model gpt-4o-mini      # 指定条目
    agentflowbot ask "你好" --config ../config.yaml  # 指定配置文件

设计上刻意只做一件事：一次一问一答，不保存历史、不流式、不带工具。
历史是 01.2 的事，流式是 01.6 的事。
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from langchain_core.messages import HumanMessage

from agentflowbot.config.app_config import load_app_config
from agentflowbot.models.factory import create_chat_model


def build_parser() -> argparse.ArgumentParser:
    """构造参数解析器。

    只注册一个子命令 ask。以后每加一个能力（01.2 会话、01.6 流式、03 工具）
    就往这里加一个子命令，而不是改 ask 的语义。
    """
    parser = argparse.ArgumentParser(
        prog="agentflowbot",
        description="AgentFlowBot 最小可运行 Agent（按章节逐章长成）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="问一句，打印一条回答")
    ask.add_argument("prompt", help="要发给模型的话")
    ask.add_argument(
        "--model",
        default=None,
        help="用哪个模型条目；不填按 config.yaml 的 primary_model",
    )
    ask.add_argument(
        "--config",
        default=None,
        help="配置文件路径；不填按四级查找（参数 → 环境变量 → cwd → 上一级）",
    )
    return parser


def run_ask(prompt: str, model_name: str | None, config_path: str | None) -> int:
    """执行一次问答，把结果打到 stdout。

    返回码约定：
        0  成功
        1  配置或调用出错（错误信息进 stderr，不抛栈）
    """
    try:
        config = load_app_config(config_path)
        model = create_chat_model(config=config, name=model_name)
        reply = model.invoke([HumanMessage(content=prompt)])
    except (FileNotFoundError, RuntimeError, StopIteration, IndexError) as exc:
        # 这四类是使用者能自己修的错（路径、vendor、条目名、空清单），
        # 所以打一行中文提示就退出，不把调用栈糊到屏幕上。
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    # reply.content 可能是 str，也可能是分块列表（多模态模型会这样）。
    # 本章只处理 str，其余情况退回 str(reply.content)。
    content = reply.content if isinstance(reply.content, str) else str(reply.content)
    print(content)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI 总入口。argv 传 None 时读 sys.argv，测试里可以直接传列表。"""
    args = build_parser().parse_args(argv)
    if args.command == "ask":
        return run_ask(args.prompt, args.model, args.config)
    return 2  # argparse 的 required=True 已经挡住这种情况，留着兜底
