# Smart Router

生产级 LLM 路由系统 —— 从规则引擎到智能分类的分层演进方案。

## 核心设计原则

1. **Token 效率优先**：L1/L2 纯本地计算，0 LLM token 开销
2. **延迟可控**：规则引擎 < 1ms，分类器可缓存
3. **可观测**：每条路由决策都有紧凑编码日志，可追踪、可分析
4. **可演进**：从硬编码 → 规则引擎 → 轻量分类 → 独立服务，分层升级

## 快速开始

```bash
pip install -r requirements.txt
```

### L1: 应用层硬编码路由

```python
from l1_client_router import ClientRouter

router = ClientRouter()

decision = router.route(
    scene="coding",
    content="帮我写一个 Python 爬虫",
    user_id="user_123"
)

print(decision.model)      # -> "claude-sonnet-4"
print(decision.code)       # -> "CD:CS:10" (紧凑编码)
print(decision.latency_ms) # -> 0.02
```

### L2: 规则引擎路由

```python
from l2 import RuleEngine, load_rules_from_yaml

engine = RuleEngine()
engine.add_rules(load_rules_from_yaml("l2/rules.yaml"))

messages = [{"role": "user", "content": "你好，请帮我review这段代码"}]
result = engine.route(messages)

if result.matched:
    print(result.model)       # -> "claude-sonnet-4"
    print(result.rule_name)   # -> "code_review"
    print(result.code)        # -> "CR:CS:10"
```

## 密码本（Codewords）

内部使用 2 字符短码标识场景和模型，提升日志和缓存的紧凑性：

| 场景 | 短码 | 模型 | 短码 |
|------|------|------|------|
| coding | CD | gpt-4o | 4O |
| greeting | GR | gpt-4o-mini | 4M |
| long_context | LC | claude-sonnet-4 | CS |
| code_review | CR | deepseek-v3.2 | D3 |

路由决策编码格式：`场景码:模型码:置信度`

例：`CD:CS:9` = coding 场景 → claude-sonnet-4 → 置信度 0.9

## 项目结构

```
smart-router/
├── l1_client_router.py      # L1: 应用层硬编码
├── l2/
│   ├── __init__.py
│   ├── codewords.py         # 语义短码系统
│   ├── engine.py            # 规则引擎核心
│   ├── config_loader.py     # YAML 配置加载
│   └── rules.yaml           # 规则配置
├── docs/
│   └── EVOLUTION_GUIDE.md   # 演进路线图
├── requirements.txt
└── README.md
```

## License

MIT
