# 本仓库的常用命令入口。
#
# 为什么不直接写 `uv run pytest`：
#   本机这个 .venv 里，`bin/python` 启动后报 3.14.7，`bin/python3.12` 才报 3.12.14。
#   uv 每次都用 `bin/python` 校验「venv 是用哪个版本建的」，看到 3.12≠3.14，
#   就删掉 venv 重建一次。功能不受影响，但每次都多打四行日志。
#   所以这里绕过 uv，直接用 venv 里的 python3.12 跑；只有建环境（install）才用 uv。
#
# 用法：make install / make test / make lint / make ask q="你好"

PY := .venv/bin/python3.12

.PHONY: install test lint ask

# 建/补环境：只在第一次或改依赖后跑。
# 必须带 --dev，否则 pytest、ruff 会被剥掉（uv 默认只装运行依赖）。
install:
	uv sync --dev

# 跑测试：直接调 python3.12 -m，绕过 uv 的版本校验。
test:
	$(PY) -m pytest tests -q

# 静态检查：ruff 是 rust 编译的真二进制，不受解释器影响，可直接跑。
lint:
	.venv/bin/ruff check .

# 命令行入口：一次一问一答。
# 配置默认读仓库根的 config.yaml，可用 config= 覆盖。
q ?=
config ?= ../config.yaml

ask:
	$(PY) -m agentflowbot ask "$(q)" --config $(config)
