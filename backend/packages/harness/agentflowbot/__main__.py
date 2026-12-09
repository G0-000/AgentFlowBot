"""让 `python -m agentflowbot` 能直接跑：把 CLI 的 main() 交给解释器当退出码。"""

from agentflowbot.cli.main import main

if __name__ == "__main__":
    raise SystemExit(main())
