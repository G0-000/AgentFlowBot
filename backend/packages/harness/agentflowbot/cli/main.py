"""命令行入口：读配置 → 造模型 → 问一句 → 打印；01.2 起可落库、可回读。

用法：
    agentflowbot ask "你好"                       不落库，只打印（01.1 的行为）
    agentflowbot ask "你好" --thread t1           本轮 user/assistant 写进消息表
    agentflowbot ask "你好" --model gpt-4o-mini   指定模型条目
    agentflowbot ask "你好" --config ../config.yaml
    agentflowbot history t1                       按 seq 回读某个会话
    agentflowbot history t1 --limit 2             只看最近两条

设计原则：
    - 不传 --thread 时，行为与 01.1 完全一致：新功能不能改变老语义
    - 每加一个能力加一个子命令或一个可选参数，不重载已有参数的含义
    - 使用者能自己修的错（路径、vendor、条目名）打一行中文进 stderr，不抛调用栈
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from langchain_core.messages import HumanMessage

from agentflowbot.config.app_config import load_app_config
from agentflowbot.models.factory import create_chat_model
from agentflowbot.persistence import (
    append_message,
    init_schema,
    list_messages,
    upsert_session_row,
)


def build_parser() -> argparse.ArgumentParser:
    """构造参数解析器：两个子命令 ask / history。

    以后每加一个能力（01.4 走图、01.6 流式、03 篇工具）就加子命令或可选参数，
    不去改 ask 已经有的语义。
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
    ask.add_argument(
        "--thread",
        default=None,
        help="会话 id；传入则把本轮 user/assistant 写进消息表，不传就只打印",
    )

    history = sub.add_parser("history", help="按 seq 打印某个会话的消息")
    history.add_argument("thread", help="会话 id")
    history.add_argument(
        "--limit",
        type=int,
        default=None,
        help="只看最近 N 条；不填打全部",
    )
    return parser


def run_ask(
    prompt: str,
    model_name: str | None,
    config_path: str | None,
    thread_id: str | None = None,
) -> int:
    """执行一次问答，把回答打到 stdout。

    顺序不能换：先读配置、造模型，再落库 user，最后才调模型。
    配错了就不写库，避免「用户问了一句、库里却多了一条模型从没见过的消息」。

    返回码：
        0  成功
        1  配置或调用出错（信息进 stderr，不抛栈）
    """
    try:
        config = load_app_config(config_path)
        model = create_chat_model(config=config, name=model_name)
        if thread_id:
            # 先建表再写：ask 和 history 谁先跑，都不依赖对方
            init_schema()
            # 第一句决定会话标题；后续轮次传进去也不会覆盖（仓储内部判断）
            upsert_session_row(thread_id, title=prompt)
            append_message(thread_id, "user", prompt)
        reply = model.invoke([HumanMessage(content=prompt)])
    except (FileNotFoundError, RuntimeError, StopIteration, IndexError) as exc:
        # 这四类是使用者能自己修的错（路径、vendor、条目名、空清单），
        # 所以打一行中文提示就退出，不把调用栈糊到屏幕上。
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    # reply.content 可能是 str，也可能是分块列表（多模态模型会这样）。
    # 本章只处理 str，其余情况退回 str(reply.content)。
    content = reply.content if isinstance(reply.content, str) else str(reply.content)
    if thread_id:
        # 落库失败不能把已经拿到的回答整轮作废，所以单独兜一层，
        # 只警告不返回 1：用户确实收到了回答。
        try:
            append_message(thread_id, "assistant", content)
        except Exception as exc:  # noqa: BLE001 - 记录并继续
            print(f"警告：回答未能落库（{exc}）", file=sys.stderr)
    print(content)
    return 0


def run_history(thread_id: str, limit: int | None = None) -> int:
    """打印某个会话的消息。没有消息时返回 1，让脚本能判断。

    只读 sqlite：不需要 --config，也不需要模型。
    """
    init_schema()
    rows = list_messages(thread_id, limit=limit)
    if not rows:
        print(f"没有找到会话 {thread_id} 的消息", file=sys.stderr)
        return 1
    for row in rows:
        print(f"seq={row['seq']}\t{row['role']}\t{row['content']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI 总入口。argv 传 None 时读 sys.argv，测试里可以直接传列表。"""
    args = build_parser().parse_args(argv)
    if args.command == "ask":
        # 第 4 个形参叫 thread_id，而 argparse 生成的属性叫 thread，名字不一样，
        # 所以这里用关键字传，避免「谁是谁」看不出来。
        return run_ask(args.prompt, args.model, args.config, thread_id=args.thread)
    if args.command == "history":
        return run_history(args.thread, args.limit)
    return 2  # argparse 的 required=True 已经挡住这种情况，留着兜底
