"""
L2 Rule Engine — YAML Config Loader

从 YAML 文件加载规则配置，支持热重载。
"""

import yaml
from pathlib import Path
from typing import List, Dict, Any, Union
from pathlib import Path

from .engine import Rule


def load_rules_from_yaml(path: Union[str, Path]) -> List[Rule]:
    """
    从 YAML 文件加载规则列表。

    YAML 格式示例：
        default_model: gpt-4o-mini

        rules:
          - name: long_context
            priority: 0
            condition:
              type: length
              value: 40000
            model: kimi-k2.6
            scene: long_context

          - name: coding
            priority: 1
            condition:
              type: keyword
              value: ["代码", "debug", "algorithm", "实现", "编写"]
            model: claude-sonnet-4
            scene: coding

          - name: greeting
            priority: 2
            condition:
              type: exact
              value: ["你好", "您好", "hi", "hello"]
            model: gpt-4o-mini
            scene: greeting
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Rules config not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    rules_data = data.get("rules", [])
    rules: List[Rule] = []

    for idx, item in enumerate(rules_data):
        condition = item.get("condition", {})
        rule = Rule(
            name=item.get("name", f"rule_{idx}"),
            priority=item.get("priority", 10),
            model=item.get("model", data.get("default_model", "gpt-4o-mini")),
            condition_type=condition.get("type", "keyword"),
            condition_value=condition.get("value", []),
            scene=item.get("scene", "unknown"),
            reason_template=item.get("reason", "matched:{rule_name}"),
        )
        rules.append(rule)

    return rules


def load_config(path: Union[str, Path]) -> Dict[str, Any]:
    """加载完整配置（含 default_model 等元信息）。"""
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
