# Task 2 安全审查 & 质量报告

> 审查文件：[workspace/task2/react_agent.py](../workspace/task2/react_agent.py) + [test_react_agent.py](../workspace/task2/test_react_agent.py)
> 审查日期：2026-05-27

---

## 一、发现的问题清单

### P0 — 必须修复（运行时崩溃 / 用户体验差）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 1 | **未处理异常** | `react_agent.py:362-419` | `run()` 主循环中 `self._call_llm(messages)` 可能抛出 `RuntimeError`（超时/API 错误/空内容），但整个 `run()` 方法没有 `try/except`。**一次 API 超时 → 整个 Session 崩溃 → CLI 进程退出**。与考题要求的"工具返回异常或超时时的处理"（mock_exam.md 第 205 行）矛盾。 |
| 2 | **未处理异常** | `react_agent.py:502` | `main()` 中 `agent.run(question)` 调用没有 `try/except`。若 LLM 调用失败，CLI 循环直接崩溃，用户看到 traceback 而非优雅错误提示。 |
| 3 | **未处理信号** | `react_agent.py:493-499` | `main()` 的 `while True` 循环没有 `except KeyboardInterrupt`。Ctrl+C 产生 traceback 退出，而非打印 "再见！" 后正常退出。 |

### P1 — 应该修复（边界条件 / 防御性编程）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 4 | **参数无校验** | `react_agent.py:276-289` | `ReActAgent.__init__` 不校验 `max_rounds`。`max_rounds=0` 或 `-1` 会导致 `range(1, 1)` 空循环，立即返回 timeout 而无任何提示。`max_rounds=100000` 虽不会崩溃但可能导致巨额 Token 消耗。 |
| 5 | **参数无校验** | `react_agent.py:276-289` | `temperature` 不校验范围。OpenAI API 要求 [0, 2]，超出范围的值会在首次调用时才报错。 |
| 6 | **输入无长度限制** | `react_agent.py:96-100` | `calculator()` 不限制表达式长度。传入 10MB 的表达式字符串会触发 `ast.parse()` 解析，可能耗尽内存。 |
| 7 | **输入无长度限制** | `react_agent.py:78-93` | `search()` 不限制关键词长度。超长关键词在 24 条 KB 上做子串匹配不会造成性能问题，但作为防御性措施应有上限。 |
| 8 | **空问题无保护** | `react_agent.py:354` | `agent.run("")` 接受空字符串问题，会浪费一次 LLM 调用。CLI 层有过滤（`if not question: continue`），但 API 层面无保护。若被其他代码调用 `run("")` 将产生无意义的 LLM 调用。 |

### P2 — 已知限制（可接受，记录即可）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 9 | **返回值歧义** | `react_agent.py:444-454` | `SessionLogger.save()` 在写入失败时仍返回路径字符串，调用方无法区分成功/失败。handoff 决策 #17 已确认"写入失败不抛异常"，但返回值语义模糊。 |
| 10 | **Prompt 注入** | `react_agent.py:357` | 用户输入直接作为 LLM user message，无过滤。恶意用户可注入 system 级指令覆盖 Agent 行为。这是 LLM 应用的固有问题（OWASP LLM01），考试环境不构成实际风险。 |
| 11 | **无并发保护** | `react_agent.py:362-419` | ReAct 循环严格串行（每轮一个工具），若 LLM 输出多个 Action 块只取第一个。符合 ReAct 范式，不是 bug。 |
| 12 | **知识库不可热更新** | `react_agent.py:46-75` | KB 硬编码在源码中，更新需改代码。handoff 决策 #13 已确认此策略，考试场景合理。 |
| 13 | **日志无大小上限** | `react_agent.py:438-454` | 多轮会话日志无大小限制，8 轮 ReAct 日志约几 KB，实际不会成为问题。 |
| 14 | **datetime_query 无日期范围校验** | `react_agent.py:136-158` | `days_until:9999-12-31` 会返回合法但无意义的大数字。Python `date` 支持 year 1-9999，不会崩溃。 |

---

## 二、按优先级排序

```
P0 (3 项)  >  P1 (5 项)  >  P2 (6 项)
```

P0 的三个问题都与 **LLM 调用失败时的异常传播** 有关，是同一根因（`_call_llm` 抛异常 → `run()` 不捕获 → `main()` 崩溃）的不同表现层。

---

## 三、最小必要修改建议

### Fix 1：run() 捕获 _call_llm 异常（P0 #1）

**文件**：[react_agent.py:354-428](../workspace/task2/react_agent.py#L354-L428)

在 `run()` 方法外层包 `try/except`，LLM 调用失败时返回 error 状态的 SessionLog 而非崩溃：

```python
def run(self, question: str) -> SessionLog:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": self.system_prompt},
        {"role": "user", "content": question},
    ]
    rounds: list[RoundRecord] = []
    retry_used = False

    try:
        for i in range(1, self.max_rounds + 1):
            # ... 现有循环逻辑（raw = self._call_llm, parse, retry, etc.）...
    except RuntimeError as e:
        return SessionLog(
            question=question,
            rounds=rounds,
            final_answer=f"[错误] LLM 调用失败: {e}",
            total_rounds=len(rounds),
            status="error",
        )

    # 超轮逻辑保持不变
    return SessionLog(...)
```

关键：`rounds` 列表在异常前已追加的记录被保留（部分执行痕迹可追溯）。

### Fix 2：main() 捕获 agent.run() 异常（P0 #2）

**文件**：[react_agent.py:501-502](../workspace/task2/react_agent.py#L501-L502)

```python
# 当前
session = agent.run(question)

# 修改为
try:
    session = agent.run(question)
except Exception as e:
    print(f"\n错误：Agent 执行失败 - {e}")
    continue
```

放在 `while True` 循环体内，一次会话失败不影响后续交互。

### Fix 3：main() 加 KeyboardInterrupt 处理（P0 #3）

**文件**：[react_agent.py:493-499](../workspace/task2/react_agent.py#L493-L499)

```python
# 当前
while True:
    question = input("> ").strip()
    ...

# 修改为
try:
    while True:
        question = input("> ").strip()
        ...
except KeyboardInterrupt:
    print("\n再见！")
```

### Fix 4：ReActAgent.__init__ 参数校验（P1 #4, #5）

**文件**：[react_agent.py:276-289](../workspace/task2/react_agent.py#L276-L289)

```python
def __init__(self, ...):
    if max_rounds < 1:
        raise ValueError(f"max_rounds 必须 ≥ 1，当前值: {max_rounds}")
    if not 0 <= temperature <= 2:
        raise ValueError(f"temperature 必须在 [0, 2] 范围内，当前值: {temperature}")
    # ... 现有初始化 ...
```

### Fix 5：calculator / search 输入长度限制（P1 #6, #7）

**文件**：[react_agent.py:96](../workspace/task2/react_agent.py#L96) 和 [react_agent.py:78](../workspace/task2/react_agent.py#L78)

```python
# calculator()
def calculator(expression: str) -> str:
    if len(expression) > 500:
        return "错误：表达式过长（最大 500 字符）"
    # ... 现有逻辑 ...

# search()
def search(keyword: str) -> list[dict]:
    if len(keyword) > 200:
        return []
    # ... 现有逻辑 ...
```

500/200 字符是 pragmatic 的上限，远大于正常使用场景。

### Fix 6：agent.run() 空问题保护（P1 #8）

**文件**：[react_agent.py:354](../workspace/task2/react_agent.py#L354)

```python
def run(self, question: str) -> SessionLog:
    if not question or not question.strip():
        return SessionLog(
            question=question,
            rounds=[],
            final_answer="[错误] 问题为空",
            total_rounds=0,
            status="error",
        )
    # ... 现有逻辑 ...
```

---

## 四、不需要改的

- **日志写入失败不抛异常**（P2 #9）：handoff 决策 #17 有意为之，不改。
- **Prompt 注入**（P2 #10）：LLM 应用固有问题，考试场景无实际威胁。
- **知识库硬编码**（P2 #12）：handoff 决策 #13 确认的架构选择。
- **`_eval_ast` 安全设计**（非问题）：白名单 + 拒绝 Call/Import/Attribute/Name 节点，calculator 安全性已正确实现，无需修改。
- **解析层两级 fallback**（非问题）：严格→宽松→重试 三层容错已足够，无需增加层级。
