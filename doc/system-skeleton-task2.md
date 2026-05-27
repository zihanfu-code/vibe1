# 系统骨架 —— 任务二：迷你 ReAct Agent

> 选定方案：方案 C（轻量类 + 函数式工具 + 分层解析）

## 1. 模块拆分

单文件 `react_agent.py`，内部分 5 层：

```
react_agent.py
├── [L1] 数据结构     — TypedDict 定义
├── [L2] 工具层       — 3 个工具函数 + 工具注册表
├── [L3] 解析层       — parse_react_output() 分层解析
├── [L4] Agent 层     — ReActAgent 类（核心循环）
├── [L5] 日志 + CLI   — SessionLogger + main() 交互入口
```

各层只依赖下一层，不跨层调用：CLI → Agent → 解析 + 工具，日志贯穿全层。

## 2. 目录结构

```
workspace/task2/
├── react_agent.py              # 全部代码（5 层）
├── prompts/
│   └── react_system.txt        # System Prompt 模板，含 {tools_description} 占位符
├── output/
│   └── agent_log_<timestamp>.json   # 运行时生成
```

## 3. 各模块职责

| 层 | 职责 | 关键要素 |
|----|------|---------|
| L1 数据结构 | 定义所有 TypedDict | `ToolEntry`、`RoundRecord`、`SessionLog` |
| L2 工具层 | 3 个工具函数 + 注册表 | `search()`、`calculator()`、`datetime_query()`、`TOOL_REGISTRY: dict[str, ToolEntry]` |
| L3 解析层 | 从 LLM 原始输出提取结构化字段 | `parse_react_output(raw)` —— 严格正则 → 宽松正则 → 返回 None |
| L4 Agent 层 | ReAct 循环 + LLM 调用 + 上下文管理 | `ReActAgent` 类，核心方法 `run(question) -> SessionLog` |
| L5 日志 + CLI | 日志收集、文件写入、交互循环 | `SessionLogger` dataclass、`main()` 函数 |

## 4. 核心接口 / 函数签名

### 4.1 工具层

```python
def search(keyword: str) -> list[dict]:
    """在硬编码知识库中做子串匹配，返回最多 5 条 {title, content}"""
    ...

def calculator(expression: str) -> str:
    """用 ast 安全计算数学表达式，返回计算结果或错误信息"""
    ...

def datetime_query(query_type: str) -> str:
    """查询日期时间，支持 today / weekday / days_until:<YYYY-MM-DD>"""
    ...

# 工具注册表
TOOL_REGISTRY: dict[str, ToolEntry] = {
    "search": {
        "fn": search,
        "description": "搜索内置知识库，输入关键词字符串，返回匹配条目列表",
        "param_desc": "关键词字符串",
    },
    "calculator": { ... },
    "datetime_query": { ... },
}
```

### 4.2 解析层

```python
def parse_react_output(raw: str) -> dict | None:
    """
    从 LLM 响应中提取结构化字段。
    策略：
      1. 严格正则匹配 Thought / Action / Action Input / Final Answer
      2. 若 1 失败，宽松匹配（大小写不敏感、允许多余空白）
      3. 若 2 失败，返回 None（触发上层重试）

    返回格式（Action 路径）:
      {"thought": str, "action": str, "action_input": str, "final_answer": None}
    返回格式（Final Answer 路径）:
      {"thought": str, "action": None, "action_input": None, "final_answer": str}
    """
    ...
```

### 4.3 Agent 层

```python
class ReActAgent:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = "exam-model-v3",
        temperature: float = 0.3,
        max_rounds: int = 8,
        max_retries: int = 1,
        tools: dict | None = None,
    ):
        self.client: openai.OpenAI
        self.system_prompt: str          # 从 prompts/react_system.txt 加载 + 填入工具描述
        self.max_rounds: int
        self.max_retries: int
        ...

    def run(self, question: str) -> SessionLog:
        """
        主循环：
        1. 初始化 messages = [system, user(question)]
        2. for round in 1..max_rounds:
             a. 调用 LLM，获取原始响应
             b. parse_react_output(raw)，失败则重试（最多 max_retries 次）
             c. 若解析出 Final Answer → 终止循环
             d. 若解析出 Action → 查 TOOL_REGISTRY 执行工具
             e. 工具结果作为 Observation 追加到 messages
             f. 记录 RoundRecord
        3. 超轮 → 标记 status="timeout"
        4. 返回 SessionLog
        """
        ...

    def _call_llm(self, messages: list[dict]) -> str:
        """封装 LLM 调用，处理超时和 API 异常，失败抛 RuntimeError"""
        ...

    def _execute_tool(self, name: str, input_str: str) -> str:
        """查注册表执行工具，不存在的工具返回错误信息，异常时返回异常描述"""
        ...
```

### 4.4 日志 + CLI 层

```python
class SessionLogger:
    """收集每轮记录，提供 to_json() 写入文件"""
    def add_round(self, record: RoundRecord) -> None: ...
    def set_final(self, answer: str | None, status: str) -> None: ...
    def to_json(self, filepath: str) -> None: ...

def main() -> None:
    """
    CLI 交互循环：
    1. 读取环境变量 → 创建 ReActAgent
    2. 打印就绪提示
    3. while True:
         input("> ") → 空输入跳过 / quit|exit 退出
         → agent.run(question) → 逐轮打印 → 输出 Final Answer
         → SessionLogger.to_json() 写入日志
    """
    ...
```

## 5. 关键数据结构

```python
from typing import TypedDict, Callable

class ToolEntry(TypedDict):
    fn: Callable                        # 工具函数
    description: str                    # 功能描述（注入 System Prompt）
    param_desc: str                     # 参数描述（注入 System Prompt）

class RoundRecord(TypedDict):
    round: int
    thought: str
    action: str | None                  # None 表示本轮直接给了 Final Answer
    action_input: str | None
    observation: str | None
    final_answer: str | None

class SessionLog(TypedDict):
    question: str
    rounds: list[RoundRecord]
    final_answer: str | None
    total_rounds: int
    status: str                         # "success" | "timeout" | "error"
```

**知识库结构**（硬编码在 L2）：

```python
KNOWLEDGE_BASE: list[dict] = [
    {"title": "...", "content": "...", "domain": "公司信息"},
    # ... ≥20 条，覆盖 ≥3 个领域
]
```

## 6. 主链路时序

```
用户输入问题
  → main() 调用 agent.run(question)
    → 加载 system prompt + 构建 messages
    → [循环] LLM 输出 → parse_react_output() 解析
      → 是 Action → 查 TOOL_REGISTRY → 执行工具 → Observation 追加到 messages → 继续循环
      → 是 Final Answer → 终止循环
    → 超 8 轮 → 强制终止
  → 逐轮打印思考过程
  → 输出 Final Answer
  → SessionLogger 写入 JSON 日志
```

## 7. 权限、隔离和边界

- **环境变量**：`EXAM_API_KEY`（优先）/ `OPENAI_API_KEY`（fallback），`EXAM_BASE_URL`（优先）/ `OPENAI_BASE_URL`（fallback）—— 与 Task 1 保持一致
- **calculator 安全边界**：仅允许 `ast.Expression` 节点，白名单运算符（`+` `-` `*` `/` `**` `()` 及数字），拒绝 `Call`、`Import`、`Attribute` 等节点
- **工具执行隔离**：工具函数不访问文件系统、不发起网络请求、不修改全局状态
- **LLM 超时**：单次调用 30 秒超时（与 Task 1 一致）
- **知识库领域** —— 覆盖"公司产品"、"行业标准"、"客户案例" 3 个通用领域（≥20 条），另加少量 Task 1 的工单摘要作为可检索内容

## 8. Prompt 模板设计要点

`prompts/react_system.txt` 需包含：

1. **角色设定**：你是一个 ReAct Agent，通过思考-行动-观察循环来回答用户问题
2. **工具列表**：`{tools_description}` 占位符，由 Agent 初始化时填入
3. **输出格式定义**（最关键）：
   - Thought: 你的思考过程
   - Action: 工具名
   - Action Input: 工具参数
   - 或 Final Answer: 最终答案
4. **规则**：
   - 每一轮只能输出一个 Action 或一个 Final Answer，不能同时
   - 如果当前信息足够回答问题，立即给出 Final Answer
   - 简单闲聊不需要工具，直接 Final Answer
   - 格式必须严格遵循，不要添加多余文字
