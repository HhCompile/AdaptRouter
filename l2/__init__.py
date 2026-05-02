"""
L2: Rule-Based Router Engine

纯本地规则引擎，支持优先级、多条件类型、配置外置。
0 LLM token 开销，延迟 < 1ms。
"""

from .engine import RuleEngine, Rule, RuleResult
from .config_loader import load_rules_from_yaml
from .codewords import (
    encode_decision,
    decode_decision,
    estimate_cost,
    scene_code,
    model_code,
    SCENE_CODES,
    MODEL_CODES,
)

__all__ = [
    "RuleEngine",
    "Rule",
    "RuleResult",
    "load_rules_from_yaml",
    "encode_decision",
    "decode_decision",
    "estimate_cost",
    "scene_code",
    "model_code",
    "SCENE_CODES",
    "MODEL_CODES",
]
