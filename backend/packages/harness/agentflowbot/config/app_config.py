"""应用配置：把根目录的 config.yaml 读成对象。

职责只有两件：
1. 找到配置文件（resolve_config_path，四级查找）
2. 读 yaml 并转成 AppConfig（load_app_config）

不做的事：不缓存、不监听文件变化、不做版本校验。
这三件都在 EvoFlow 的 app_config.py 里（它有 1005 行），属于第 09 篇的治理范围。
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from agentflowbot.config.model_config import ModelConfig


@dataclass
class AppConfig:
    """整个应用的配置。字段名与 yaml 的顶层键一一对应。"""

    log_level: str = "info"
    # 日志级别。本章不真的配置 logger，只把值读出来放着。

    models: list[ModelConfig] = field(default_factory=list)
    # 模型条目列表。必须用 field(default_factory=list)：
    # 写成 `models: list[ModelConfig] = []` 会让所有 AppConfig 实例共享同一个列表，
    # 一个实例 append，另一个实例也会看到（dataclass 的经典坑）。

    primary_model: str | None = None
    # 默认用哪个条目（存的是 name，不是 ModelConfig 本身）。
    # None 表示不指定，工厂会退到 models[0]。

    def model(self, name: str) -> ModelConfig:
        """按条目名取一个 ModelConfig。

        Args:
            name: 条目的 name 字段值。

        Returns:
            匹配到的第一个 ModelConfig。

        Raises:
            StopIteration: 找不到时由 next() 抛出。本章不包装成友好报错，
                因为测试要靠它区分「配置写错」和「模型调用失败」。
        """
        return next(m for m in self.models if m.name == name)


def resolve_config_path(path: str | Path | None = None) -> Path:
    """按四级顺序找一个存在的 config.yaml。

    顺序（与 EvoFlow 的 AppConfig.resolve_config_path 一致，只换了环境变量名）：
        1. 函数参数 path
        2. 环境变量 AGENTFLOWBOT_CONFIG_PATH
        3. cwd/config.yaml
        4. cwd 的上一级/config.yaml

    为什么要有 3、4 两级：配置文件放在仓库根，而命令通常在 backend/ 下跑，
    cwd 里没有 config.yaml，只有往上一级才找得到。

    Args:
        path: 显式指定的路径。传了就只用它，不再往后找。

    Returns:
        一个确实存在的 Path。

    Raises:
        FileNotFoundError: 四级都没找到，或显式路径/环境变量指向了不存在的文件。
    """
    # ---- 第 1 级：调用方显式传入。测试走这条，路径可控、互不干扰。----
    if path:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"配置不存在：{p}")
        return p

    # ---- 第 2 级：环境变量。容器/CI 里常用，避免把路径写死在代码。----
    env = os.getenv("AGENTFLOWBOT_CONFIG_PATH")
    if env:
        p = Path(env)
        if not p.exists():
            # 这里必须报错而不是悄悄回退：说明环境变量配错了，回退会掩盖问题。
            raise FileNotFoundError(f"AGENTFLOWBOT_CONFIG_PATH 指向的文件不存在：{p}")
        return p

    # ---- 第 3、4 级：cwd 与上一级。顺序不能反，cwd 优先。----
    for cand in (Path.cwd() / "config.yaml", Path.cwd().parent / "config.yaml"):
        if cand.exists():
            return cand

    raise FileNotFoundError("cwd 与上一级目录都没有 config.yaml")


def load_app_config(path: str | Path | None = None) -> AppConfig:
    """读 yaml 并转成 AppConfig。

    只认三个顶层键：log_level、models、primary_model。
    yaml 里多出来的键会被忽略（本章不做严格校验）。

    Args:
        path: 配置文件路径；None 时走 resolve_config_path 的四级查找。

    Returns:
        AppConfig 实例。

    Raises:
        FileNotFoundError: 配置文件找不到。
        TypeError: 某个 model 条目带了 ModelConfig 不认识的键
            （因为 ModelConfig(**item) 是严格构造）。
    """
    # `or {}` 不是防御性写法，是必需的：空文件、只有注释的文件，
    # yaml.safe_load 都返回 None，不加兜底下一行就 AttributeError。
    data = yaml.safe_load(resolve_config_path(path).read_text(encoding="utf-8")) or {}

    return AppConfig(
        log_level=data.get("log_level", "info"),
        # 每一项展开成关键字参数构造 ModelConfig；yaml 的键名必须与字段名逐字一致。
        models=[ModelConfig(**item) for item in data.get("models", [])],
        primary_model=data.get("primary_model"),
    )
