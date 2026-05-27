# 系统骨架 —— 任务一：智能分类器

## 1. 模块拆分

虽然代码写入单个 `classifier.py`，但内部按职责分为 4 个模块（函数组）：

| 模块 | 核心函数 | 职责 |
|------|---------|------|
| 校验模块 | `load_tickets()`, `validate_ticket()`, `split_tickets()` | 读 JSON、逐条校验、分离合规/不合规 |
| LLM 模块 | `load_prompt_template()`, `call_llm()`, `parse_llm_response()` | 读 Prompt 模板、调用 API、解析 JSON（含重试） |
| 分类模块 | `classify_ticket()` | 组装 Prompt、调用 LLM、计时、返回分类结果 |
| 报告模块 | `write_outputs()`, `print_summary()` | 写两个 JSON 文件、打印 stdout 统计 |

## 2. 目录结构

```
workspace/task1/
├── classifier.py              # 主程序（全部逻辑）
├── prompts/
│   └── classify.txt           # Prompt 模板（含 {ticket_text} 占位符）
├── output/
│   ├── invalid_tickets.json   # 不合规工单（程序生成）
│   └── classified_tickets.json # 分类结果（程序生成）
```

外部依赖：
```
data/
└── tickets.json               # 输入数据（自己构造，已就位）
```

## 3. 各模块职责

### 校验模块
- 从 `data/tickets.json` 读取工单列表
- 逐条检查：`id` 非空字符串、`text` 非空且长度 ≥ 10
- 不合规工单附上 `reason` 字段说明原因
- 返回 `(valid_tickets, invalid_tickets)` 两个列表

### LLM 模块
- 从 `prompts/classify.txt` 读取模板文本
- 用 `{ticket_text}` 占位符替换工单内容
- 通过 `openai.OpenAI` 客户端调用 Chat Completions（温度 0.1，模型 `exam-model-v3`）
- 从响应中提取 JSON，失败则重试（最多 2 次），用 `json.loads` 解析后校验必填字段
- 若重试耗尽仍失败，返回错误标记对象

### 分类模块
- 对单条工单：组装 Prompt → 调用 LLM → 解析结果 → 记录耗时
- 返回 `ClassifiedTicket`（含原始字段 + 分类结果 + 耗时）

### 报告模块
- 将不合规列表写入 `output/invalid_tickets.json`
- 将分类结果列表写入 `output/classified_tickets.json`
- stdout 打印统计摘要：
  - 各类别工单数量
  - `urgency=high` 的工单列表
  - 各类 sentiment 占比（positive / neutral / negative）
  - 处理耗时 Top 3

## 4. 核心接口 / 函数签名

```python
from typing import TypedDict, NotRequired

class RawTicket(TypedDict):
    id: str | None
    text: str | None
    channel: str | None
    priority: str | None

class InvalidTicket(RawTicket):
    reason: str  # 不合规原因

class ExtractionResult(TypedDict):
    category: str          # 5 个类别之一
    order_id: str | None
    product_name: str | None
    sentiment: str         # positive / neutral / negative
    urgency: str           # low / medium / high
    summary: str           # ≤15 字

class ClassifiedTicket(RawTicket):
    category: str
    order_id: str | None
    product_name: str | None
    sentiment: str
    urgency: str
    summary: str
    processing_time_ms: float
    error_reason: str | None  # 解析失败时为错误描述，成功时为 null

# --- 校验模块 ---
def load_tickets(filepath: str) -> list[RawTicket]: ...
def validate_ticket(ticket: RawTicket) -> str | None: ...  # 返回 None 表示合规，否则返回错误原因
def split_tickets(tickets: list[RawTicket]) -> tuple[list[RawTicket], list[InvalidTicket]]: ...

# --- LLM 模块 ---
def load_prompt_template(filepath: str) -> str: ...
def build_prompt(template: str, ticket_text: str) -> str: ...
def call_llm(prompt: str, client: openai.OpenAI) -> str: ...  # 返回 LLM 原始响应文本
def parse_llm_response(raw: str) -> ExtractionResult: ...  # 提取 JSON 并解析，失败抛异常

# --- 分类模块 ---
def classify_ticket(
    ticket: RawTicket,
    template: str,
    client: openai.OpenAI,
    max_retries: int = 2
) -> ClassifiedTicket: ...

# --- 报告模块 ---
def write_outputs(
    invalid: list[InvalidTicket],
    classified: list[ClassifiedTicket],
    output_dir: str
) -> None: ...
def print_summary(classified: list[ClassifiedTicket]) -> None: ...

# --- 主入口 ---
def main() -> None: ...
```

## 5. 关键数据结构

### 输入（data/tickets.json）
```json
[
  {
    "id": "TKT-001",
    "text": "我的订单 #8823 已经三天没发货了...",
    "channel": "在线客服",
    "priority": null
  }
]
```

### 输出 —— 不合规工单（output/invalid_tickets.json）
```json
[
  {
    "id": "",
    "text": "订单号丢失了，但我需要查一下物流状态",
    "channel": "在线客服",
    "priority": null,
    "reason": "id 为空"
  }
]
```

### 输出 —— 分类结果（output/classified_tickets.json）
```json
[
  {
    "id": "TKT-001",
    "text": "我的订单 #8823 已经三天没发货了...",
    "channel": "在线客服",
    "priority": null,
    "category": "订单与物流",
    "order_id": "8823",
    "product_name": null,
    "sentiment": "negative",
    "urgency": "high",
    "summary": "订单延迟发货投诉",
    "processing_time_ms": 1234.56,
    "error_reason": null
  },
  {
    "id": "TKT-099",
    "text": "这是一条处理失败的工单示例...",
    "channel": "在线客服",
    "priority": null,
    "category": "error",
    "order_id": null,
    "product_name": null,
    "sentiment": "error",
    "urgency": "error",
    "summary": "error",
    "processing_time_ms": 15001.23,
    "error_reason": "LLM 响应 JSON 解析失败（已重试 2 次）"
  }
]
```

## 6. 主链路时序

```
读取 tickets.json → 逐条校验 → 分离合规/不合规 → 写 invalid_tickets.json
→ 读 classify.txt 模板 → 对每条合规工单：填充模板 → 调 LLM（失败重试≤2次）→ 解析 JSON → 计时
→ 写 classified_tickets.json → stdout 打印统计摘要
```

## 7. 权限、隔离和边界

- **API Key**：优先从 `EXAM_API_KEY` 读取，兼容 `OPENAI_API_KEY`，不硬编码，不写入日志
- **API Base URL**：优先从 `EXAM_BASE_URL` 读取，兼容 `OPENAI_BASE_URL`
- **网络边界**：LLM 调用设置超时（建议 30 秒），超时视为可重试的失败
- **文件边界**：
  - 只读取 `data/tickets.json` 和 `prompts/classify.txt`
  - 只写入 `output/` 目录下的两个 JSON 文件
  - 不访问其他路径
- **错误隔离**：单条工单的 LLM 调用或解析失败不影响其他工单。解析彻底失败的工单仍写入 `classified_tickets.json`，category/sentiment 等字段填 `"error"`，附加 `error_reason` 字段说明原因
