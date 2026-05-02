"""
L1: Application-Level Hardcoded Router

特点：
- 0 LLM token 开销（纯本地计算）
- 延迟 < 1ms
- 基于业务上下文硬编码路由
- 内置长文本自动切换
- 支持语义短码日志

适用场景：业务场景明确（<=10 种）、追求极致性能和稳定性的项目。
"""

import time
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

from l2.codewords import encode_decision, estimate_cost, scene_code, model_code

# ── Logging Setup ───────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("l1_router")


# ── Data Structures ─────────────────────────────────────────────

@dataclass
class RouteDecision:
    """路由决策结果。"""
    model: str
    scene: str
    reason: str
    confidence: float = 1.0
    latency_ms: float = 0.0
    estimated_cost: float = 0.0
    code: str = ""  # 紧凑编码，如 "CD:CS:9"
    metadata: Dict[str, Any] = field(default_factory=dict)


# ── Scene → Model Mapping ───────────────────────────────────────
# 业务场景到模型的映射表
SCENE_MODEL_MAP = {
    "code_review": "claude-sonnet-4",      # 代码审查：Claude 擅长
    "coding": "claude-sonnet-4",           # 编程：Claude 代码能力强
    "debug": "claude-sonnet-4",            # 调试：Claude 擅长分析
    "security": "claude-sonnet-4",         # 安全审计：Claude 谨慎
    "testing": "claude-sonnet-4",          # 测试：Claude 代码能力
    "creative_writing": "gpt-4o",          # 创意写作：GPT-4o 均衡
    "data_analysis": "gpt-4o",             # 数据分析：GPT-4o 均衡
    "translation": "gpt-4o-mini",          # 翻译：轻量任务
    "summarization": "gpt-4o-mini",        # 摘要：轻量任务
    "greeting": "gpt-4o-mini",             # 问候： cheapest
    "chat": "gpt-4o-mini",                 # 闲聊： cheapest
    "qa": "gpt-4o-mini",                   # 简单问答： cheapest
}

# 兜底模型
DEFAULT_MODEL = "gpt-4o-mini"

# 长文本阈值（字符数）→ 自动切换到长上下文模型
LONG_CONTEXT_THRESHOLD = 40000
LONG_CONTEXT_MODEL = "kimi-k2.6"


class ClientRouter:
    """
    L1 客户端路由器。

    使用方式：
        router = ClientRouter()
        decision = router.route(
            scene="coding",
            content="帮我写一个 Python 爬虫",
            user_id="user_123"
        )
        print(decision.model)  # -> "claude-sonnet-4"
    """

    def __init__(self, default_model: str = DEFAULT_MODEL):
        self.default_model = default_model
        self._decision_count = 0
        self._scene_stats: Dict[str, int] = {}

    def route(
        self,
        scene: str,
        content: str = "",
        user_id: Optional[str] = None,
        force_model: Optional[str] = None,
    ) -> RouteDecision:
        """
        执行路由决策。

        Args:
            scene: 业务场景（如 "coding", "greeting"）
            content: 用户输入内容（用于长文本检测）
            user_id: 用户标识（用于统计）
            force_model: 强制指定模型（跳过路由）

        Returns:
            RouteDecision: 包含目标模型、原因、成本估算等
        """
        start = time.perf_counter()

        # 1. 强制模型覆盖（最高优先级）
        if force_model:
            decision = self._build_decision(
                model=force_model,
                scene=scene,
                reason="force_model",
                start=start,
            )
            self._log(decision, user_id)
            return decision

        # 2. 长文本检测（P0 优先级）
        content_len = len(content) if content else 0
        if content_len > LONG_CONTEXT_THRESHOLD:
            decision = self._build_decision(
                model=LONG_CONTEXT_MODEL,
                scene="long_context",
                reason=f"content_length={content_len}>{LONG_CONTEXT_THRESHOLD}",
                start=start,
                metadata={"original_scene": scene, "content_length": content_len},
            )
            self._log(decision, user_id)
            return decision

        # 3. 场景映射
        model = SCENE_MODEL_MAP.get(scene, self.default_model)
        reason = f"scene_map:{scene}"

        decision = self._build_decision(
            model=model,
            scene=scene,
            reason=reason,
            start=start,
            metadata={"content_length": content_len},
        )
        self._log(decision, user_id)
        return decision

    def _build_decision(
        self,
        model: str,
        scene: str,
        reason: str,
        start: float,
        confidence: float = 1.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RouteDecision:
        """构建 RouteDecision 对象。"""
        latency_ms = (time.perf_counter() - start) * 1000
        cost = estimate_cost(model)
        code = encode_decision(scene, model, confidence)

        return RouteDecision(
            model=model,
            scene=scene,
            reason=reason,
            confidence=confidence,
            latency_ms=round(latency_ms, 3),
            estimated_cost=cost,
            code=code,
            metadata=metadata or {},
        )

    def _log(self, decision: RouteDecision, user_id: Optional[str] = None):
        """记录路由决策日志。"""
        self._decision_count += 1
        self._scene_stats[decision.scene] = self._scene_stats.get(decision.scene, 0) + 1

        logger.info(
            f"[L1] code={decision.code} scene={scene_code(decision.scene)} "
            f"model={model_code(decision.model)} reason={decision.reason} "
            f"latency={decision.latency_ms}ms cost=¥{decision.estimated_cost} "
            f"user={user_id or 'anon'}"
        )

    def stats(self) -> Dict[str, Any]:
        """返回路由统计信息。"""
        return {
            "total_decisions": self._decision_count,
            "scene_distribution": self._scene_stats,
            "default_model": self.default_model,
        }


# ── Quick Usage ─────────────────────────────────────────────────

if __name__ == "__main__":
    router = ClientRouter()

    # 场景 1: 编程
    d1 = router.route(scene="coding", content="帮我写一个 Python 爬虫")
    print(f"Coding -> {d1.model} ({d1.code}) latency={d1.latency_ms}ms")

    # 场景 2: 问候
    d2 = router.route(scene="greeting", content="你好")
    print(f"Greeting -> {d2.model} ({d2.code}) latency={d2.latency_ms}ms")

    # 场景 3: 长文本
    d3 = router.route(scene="qa", content="x" * 50000)
    print(f"Long context -> {d3.model} ({d3.code}) reason={d3.reason}")

    # 场景 4: 强制模型
    d4 = router.route(scene="coding", force_model="deepseek-v3.2")
    print(f"Force model -> {d4.model} ({d4.code}) reason={d4.reason}")

    # 统计
    print(f"\nStats: {router.stats()}")
