"""
L2 Rule Engine Core

支持的条件类型：
- keyword: 关键词匹配（多关键词 OR）
- regex: 正则匹配
- length: 内容长度判断（字符数）
- contains: 子串包含（多子串 OR）
- exact: 精确匹配（开头匹配）

规则按 priority 排序（数字越小优先级越高）。
同 priority 内按配置顺序匹配。
"""

import re
import time
import logging
from dataclasses import dataclass, field
from typing import Callable, Optional, Dict, Any, List

from .codewords import encode_decision, estimate_cost, scene_code, model_code

logger = logging.getLogger("l2_engine")


# ── Data Structures ─────────────────────────────────────────────

@dataclass
class Rule:
    """单条规则定义。"""
    name: str
    priority: int          # 越小越优先，默认 10
    model: str             # 目标模型
    condition_type: str    # keyword / regex / length / contains / exact
    condition_value: Any   # 条件值（根据 type 变化）
    scene: str = "unknown" # 业务场景标记
    reason_template: str = "matched:{rule_name}"  # 原因模板


@dataclass
class RuleResult:
    """规则匹配结果。"""
    matched: bool
    model: str = ""
    scene: str = "unknown"
    rule_name: str = ""
    reason: str = ""
    confidence: float = 1.0
    latency_ms: float = 0.0
    estimated_cost: float = 0.0
    code: str = ""


# ── Condition Evaluators ────────────────────────────────────────

def _eval_keyword(user_text: str, keywords: List[str]) -> bool:
    """关键词匹配（任一命中即 true，忽略大小写）。"""
    text_lower = user_text.lower()
    return any(kw.lower() in text_lower for kw in keywords)


def _eval_regex(user_text: str, patterns: List[str]) -> bool:
    """正则匹配（任一命中即 true）。"""
    for p in patterns:
        try:
            if re.search(p, user_text, re.IGNORECASE):
                return True
        except re.error:
            logger.warning(f"Invalid regex pattern: {p}")
    return False


def _eval_length(user_text: str, threshold: int) -> bool:
    """长度判断（超过阈值即 true）。"""
    return len(user_text) > threshold


def _eval_contains(user_text: str, substrings: List[str]) -> bool:
    """子串包含（任一命中即 true）。"""
    return any(sub in user_text for sub in substrings)


def _eval_exact(user_text: str, prefixes: List[str]) -> bool:
    """精确前缀匹配（忽略大小写和首尾空格）。"""
    stripped = user_text.strip().lower()
    return any(stripped.startswith(p.lower()) for p in prefixes)


_EVALUATORS: Dict[str, Callable] = {
    "keyword": _eval_keyword,
    "regex": _eval_regex,
    "length": _eval_length,
    "contains": _eval_contains,
    "exact": _eval_exact,
}


# ── Rule Engine ─────────────────────────────────────────────────

class RuleEngine:
    """
    L2 规则引擎。

    使用方式：
        engine = RuleEngine()
        engine.add_rules_from_yaml("rules.yaml")

        messages = [{"role": "user", "content": "你好"}]
        result = engine.route(messages)

        if result.matched:
            print(result.model)  # -> "gpt-4o-mini"
    """

    def __init__(self, default_model: str = "gpt-4o-mini"):
        self.default_model = default_model
        self.rules: List[Rule] = []
        self._match_count = 0
        self._rule_hit_stats: Dict[str, int] = {}
        self._scene_stats: Dict[str, int] = {}

    def add_rule(self, rule: Rule) -> None:
        """添加单条规则。"""
        if rule.condition_type not in _EVALUATORS:
            raise ValueError(f"Unknown condition_type: {rule.condition_type}")
        self.rules.append(rule)
        # 按 priority 排序，同 priority 保持添加顺序
        self.rules.sort(key=lambda r: r.priority)

    def add_rules(self, rules: List[Rule]) -> None:
        """批量添加规则。"""
        for rule in rules:
            self.add_rule(rule)

    def route(self, messages: List[Dict[str, Any]]) -> RuleResult:
        """
        对消息列表执行规则匹配。

        Args:
            messages: OpenAI 格式的 messages 列表

        Returns:
            RuleResult: 匹配结果（matched=False 表示走兜底）
        """
        start = time.perf_counter()

        # 提取用户文本（只取 user 角色的 content）
        user_text = " ".join(
            str(m.get("content", ""))
            for m in messages
            if m.get("role") == "user"
        )
        user_text_stripped = user_text.strip()

        # 按优先级遍历规则
        for rule in self.rules:
            evaluator = _EVALUATORS[rule.condition_type]
            matched = evaluator(user_text_stripped, rule.condition_value)

            if matched:
                latency_ms = (time.perf_counter() - start) * 1000
                reason = rule.reason_template.format(rule_name=rule.name)
                code = encode_decision(rule.scene, rule.model, 1.0)
                cost = estimate_cost(rule.model)

                self._match_count += 1
                self._rule_hit_stats[rule.name] = self._rule_hit_stats.get(rule.name, 0) + 1
                self._scene_stats[rule.scene] = self._scene_stats.get(rule.scene, 0) + 1

                logger.info(
                    f"[L2] MATCH rule={rule.name} code={code} "
                    f"scene={scene_code(rule.scene)} model={model_code(rule.model)} "
                    f"latency={latency_ms:.3f}ms"
                )

                return RuleResult(
                    matched=True,
                    model=rule.model,
                    scene=rule.scene,
                    rule_name=rule.name,
                    reason=reason,
                    confidence=1.0,
                    latency_ms=round(latency_ms, 3),
                    estimated_cost=cost,
                    code=code,
                )

        # 兜底：无规则命中
        latency_ms = (time.perf_counter() - start) * 1000
        code = encode_decision("unknown", self.default_model, 0.0)
        cost = estimate_cost(self.default_model)

        logger.info(
            f"[L2] FALLBACK code={code} model={model_code(self.default_model)} "
            f"latency={latency_ms:.3f}ms"
        )

        return RuleResult(
            matched=False,
            model=self.default_model,
            scene="unknown",
            rule_name="fallback",
            reason="no_rule_matched",
            confidence=0.0,
            latency_ms=round(latency_ms, 3),
            estimated_cost=cost,
            code=code,
        )

    def stats(self) -> Dict[str, Any]:
        """返回引擎统计信息。"""
        return {
            "total_routes": self._match_count,
            "rule_hit_distribution": self._rule_hit_stats,
            "scene_distribution": self._scene_stats,
            "rule_count": len(self.rules),
            "default_model": self.default_model,
        }

    def reload_rules(self, rules: List[Rule]) -> None:
        """热重载规则（线程安全由调用方保证）。"""
        self.rules = []
        self.add_rules(rules)
        logger.info(f"Rules reloaded: {len(self.rules)} rules active")
