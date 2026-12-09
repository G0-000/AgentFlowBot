"""模型工厂：按配置造出一个「能 invoke 的对象」。

上层代码（01.4 起的图、01.5 的工具循环）只认这个工厂的返回值：
拿到什么就 invoke 什么，从不检查背后是真模型还是替身。

为什么要替身：没有 API key、没有网络、不想烧钱时，仍然要能跑通整条链路。
StubChatModel 就是干这个的——它实现了与真模型相同的最小接口（invoke / bind_tools）。
"""

from typing import Any

from langchain_core.messages import AIMessage

from agentflowbot.config.app_config import AppConfig


class StubChatModel:
    """离线替身：回显最后一条消息，不连网、不花 token。"""

    def __init__(self, *, fixed_output: str | None = None) -> None:
        # fixed_output 一旦给了，就无视输入、固定返回它。
        # 用途：写确定性测试（断言必须是某个字符串），不依赖回显逻辑。
        self.fixed_output = fixed_output

    def invoke(self, messages: list[Any]) -> AIMessage:
        """与真模型同签名：收消息列表，返回一条 AIMessage。

        Args:
            messages: 消息列表。元素可能是 BaseMessage，也可能是纯字符串
                （01.2 之前，调用方常常直接传 dict 或 str）。

        Returns:
            AIMessage。content 要么是 fixed_output，要么是 "echo: <最后一条的内容>"。
        """
        if self.fixed_output is not None:
            return AIMessage(content=self.fixed_output)

        # 空列表也要能返回，不能 messages[-1] 直接炸。
        last = messages[-1] if messages else ""

        # getattr 兜底：last 是 BaseMessage 时取 .content，是字符串时原样用自己。
        # 这样本方法对「消息对象」和「裸字符串」两种调用方式都成立。
        return AIMessage(content=f"echo: {getattr(last, 'content', last)}")

    def bind_tools(self, tools: list[Any]) -> "StubChatModel":
        """真模型绑定工具后会返回一个新对象；替身没有工具概念，返回自身。

        保留这个方法，是为了 01.5 的工具循环能无条件调用 model.bind_tools(tools)，
        不必写 `if isinstance(model, StubChatModel)` 这种分支。
        """
        return self


def create_chat_model(*, config: AppConfig, name: str | None = None) -> Any:
    """按 vendor 造模型对象。

    选择顺序：显式 name > config.primary_model > config.models[0]。
    显式传 config 而不是读全局单例，是为了测试能造任意配置、互不污染。

    Args:
        config: 已经加载好的 AppConfig。
        name: 要用哪个模型条目；None 表示按 primary_model 走。

    Returns:
        StubChatModel 或 ChatOpenAI 实例，两者都有 invoke 方法。

    Raises:
        RuntimeError: vendor 不认识；或选了 openai 但没装 langchain-openai。
        StopIteration: 指定的 name 在 models 里不存在。
        IndexError: models 为空且既没给 name 也没设 primary_model。
    """
    selected = name or config.primary_model
    # 指定了名字就按名查（查不到会抛 StopIteration），否则退到第一个条目。
    entry = config.model(selected) if selected else config.models[0]

    # ---- 分支 1：离线替身。本章默认路径，不需要任何密钥。----
    if entry.vendor == "stub":
        return StubChatModel()

    # ---- 分支 2：真 SDK。----
    if entry.vendor == "openai":
        try:
            # 延迟导入是刻意的：langchain-openai 是可选依赖，
            # 放文件顶部的话，没装它就连 stub 路径都 import 不进来。
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise RuntimeError("在线模型需要先 uv add langchain-openai") from exc
        return ChatOpenAI(model=entry.model, base_url=entry.base_url, api_key=entry.api_key)

    # ---- 其余一律报错，不静默回退到 stub。----
    # 静默回退的后果：你以为在调真模型，其实在自言自语，排查会绕很久。
    raise RuntimeError(f"未知 vendor：{entry.vendor}")
