"""模型条目：config.yaml 里 models 下的每一项，都会变成一个 ModelConfig。

这一层只负责「数据长什么样」，不负责连模型、不负责调 API。
真正把条目变成模型对象的，是 models/factory.py 里的 create_chat_model()。

字段取自 EvoFlow 的 evoflow/config/model_config.py，但只留了最小 5 个：
EvoFlow 那份有 30 多个（thinking、多凭证池、fallback、健康状态…），
那些属于第 09 篇，本章不要抄。
"""

from dataclasses import dataclass


@dataclass
class ModelConfig:
    """一个模型条目：叫什么、用哪家、模型名是什么、怎么连。"""

    # ---- 必填两项：没有它们，条目无法被识别，也无法发起调用 ----
    name: str
    # 条目名。AppConfig.model(name) 按它查，primary_model 也按它选。
    # 例：offline / gpt-4o-mini。它只是本地的别名，和供应商侧的模型名可以不同。

    model: str
    # 供应商侧的模型名，会原样传给 SDK。例：gpt-4o-mini、qwen2.5-7b-instruct。

    # ---- 选填三项：决定走哪条路、怎么连 ----
    vendor: str = "openai"
    # 供应商分派开关，工厂按它选实现：
    #   "stub"   → 离线替身，不连网、不花钱（没 API key 时的默认路径）
    #   "openai" → 真 SDK（ChatOpenAI）
    # 写错值不会静默降级，工厂会直接抛 RuntimeError。

    base_url: str | None = None
    # 自定义网关地址，例：https://api.openai.com/v1。
    # 留 None 表示用 SDK 的默认地址；接第三方中转或本地模型时必须填。

    api_key: str | None = None
    # 密钥。练习期留空即可，因为 stub 分支根本不读它。
    # 真调模型时，按 §4.3 的口径改成 $OPENAI_API_KEY，让 .env 提供值。
