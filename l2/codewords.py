"""
Codewords — 语义短码系统（密码本）

内部流转使用 2~3 字符短码，提升可读性和紧凑性。
注意：此密码本仅用于系统内部标识、日志、缓存 key，
不用于 LLM token 压缩（LLM tokenizer 已是最优）。
"""

from typing import Dict

# ── Scene Fingerprints ──────────────────────────────────────────
# 业务场景 → 2 字母短码
SCENE_CODES: Dict[str, str] = {
    "coding": "CD",           # 编程/写代码
    "code_review": "CR",      # 代码审查
    "debug": "DB",            # 调试
    "greeting": "GR",         # 问候/寒暄
    "chat": "CH",             # 闲聊
    "long_context": "LC",     # 长文本处理
    "creative_writing": "CW", # 创意写作
    "data_analysis": "DA",    # 数据分析
    "translation": "TR",      # 翻译
    "summarization": "SM",    # 摘要
    "qa": "QA",               # 知识问答
    "security": "SE",         # 安全/审计
    "testing": "TE",          # 测试相关
    "unknown": "UN",          # 未知/兜底
}

# 反向查找
_CODE_TO_SCENE: Dict[str, str] = {v: k for k, v in SCENE_CODES.items()}

# ── Model Fingerprints ──────────────────────────────────────────
# 模型名 → 2 字符短码
MODEL_CODES: Dict[str, str] = {
    "gpt-4o": "4O",
    "gpt-4o-mini": "4M",
    "claude-sonnet-4": "CS",
    "claude-haiku-4": "CH",
    "deepseek-v3.2": "D3",
    "deepseek-chat": "DC",
    "kimi-k2.6": "K2",
    "minimax-m2.5": "M2",
    "glm-5.1": "G5",
    "default": "DF",
}

# 反向查找
_CODE_TO_MODEL: Dict[str, str] = {v: k for k, v in MODEL_CODES.items()}

# ── Route Decision Compact Encoding ─────────────────────────────
# 格式: "场景码:模型码:置信度(0-9)"
# 例: "CD:CS:9" → coding → claude-sonnet-4 → 置信度 0.9


def encode_decision(scene: str, model: str, confidence: float = 1.0) -> str:
    """将路由决策编码为紧凑字符串。"""
    sc = SCENE_CODES.get(scene, "UN")
    mc = MODEL_CODES.get(model, "DF")
    cf = max(0, min(9, int(confidence * 10)))
    return f"{sc}:{mc}:{cf}"


def decode_decision(code: str) -> dict:
    """解码紧凑字符串为路由决策。"""
    parts = code.split(":")
    if len(parts) != 3:
        return {"scene": "unknown", "model": "default", "confidence": 0.0}
    sc, mc, cf = parts
    return {
        "scene": _CODE_TO_SCENE.get(sc, "unknown"),
        "model": _CODE_TO_MODEL.get(mc, "default"),
        "confidence": int(cf) / 10.0,
    }


def scene_code(scene: str) -> str:
    """获取场景短码。"""
    return SCENE_CODES.get(scene, "UN")


def model_code(model: str) -> str:
    """获取模型短码。"""
    return MODEL_CODES.get(model, "DF")


# ── Cost Reference (¥ / 1M tokens) ──────────────────────────────
# 用于成本估算和决策记录
MODEL_COST: Dict[str, Dict[str, float]] = {
    "gpt-4o": {"input": 20.0, "output": 60.0},
    "gpt-4o-mini": {"input": 1.5, "output": 6.0},
    "claude-sonnet-4": {"input": 15.0, "output": 75.0},
    "claude-haiku-4": {"input": 2.5, "output": 12.5},
    "deepseek-v3.2": {"input": 2.0, "output": 8.0},
    "deepseek-chat": {"input": 1.0, "output": 2.0},
    "kimi-k2.6": {"input": 10.0, "output": 60.0},
    "minimax-m2.5": {"input": 2.5, "output": 10.0},
    "glm-5.1": {"input": 15.0, "output": 80.0},
}


def estimate_cost(model: str, input_tokens: int = 1000, output_tokens: int = 500) -> float:
    """估算单次请求成本（人民币）。"""
    cost = MODEL_COST.get(model, MODEL_COST["gpt-4o-mini"])
    input_cost = (input_tokens / 1_000_000) * cost["input"]
    output_cost = (output_tokens / 1_000_000) * cost["output"]
    return round(input_cost + output_cost, 6)
