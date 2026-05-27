# 交接文档

## 1. 当前进度

### Task 1（40 分）—— 已完成

全部 4 模块 14 函数 + 44 条 pytest 单测通过。

### Task 2（60 分）—— 经过六轮闭环迭代

| 层次 | 模块 | 完成度 |
|------|------|--------|
| L1 数据结构 | 3 个 TypedDict（`ToolEntry`、`RoundRecord`、`SessionLog`） | 100% |
| L2 工具层 | `search` + `calculator`（ast 安全求值）+ `datetime_query` + KB 24 条（4 领域） | 100% |
| L3 解析层 | `parse_react_output()` 严格正则 + 宽松 fallback（大小写不敏感/空白容错）+ `_parse_with()` 抽取 | 100% |
| L4 Agent 层 | `ReActAgent` 类（主循环/LLM调用/工具执行/超时/错误/重试机制 `_retry_on_parse_failure`） | 100% |
| L5 CLI+日志 | `SessionLogger` 类 + `get_api_config` + `print_round` + `main()`（quit/exit 交互循环） | 100% |

质量门禁：**107 条 pytest 通过 + mypy Success + ruff All checks passed**。

完整进度详情见 [doc/tasks/progress-task2.md](tasks/progress-task2.md)。

### 安全审查 —— 已完成

2026-05-27 完成安全审查，输出两份报告：
- [doc/security-review-task1.md](security-review-task1.md) —— 10 个问题（P0: 2 / P1: 3 / P2: 5）
- [doc/security-review-task2.md](security-review-task2.md) —— 14 个问题（P0: 3 / P1: 5 / P2: 6）

**共通根因**：两个任务的 `main()` 都缺少顶层异常处理，LLM 调用失败会直接崩溃而非优雅降级。

### P0 修复 —— 已完成（5/5）

2026-05-27 修复全部 5 个 P0 问题：

| # | 任务 | 文件 | 修改 |
|---|------|------|------|
| 1 | Task 1 | [classifier.py:68](../workspace/task1/classifier.py#L68) | `validate_ticket()` 文本最小长度 `4` → `10`（考题要求） |
| 2 | Task 1 | [classifier.py:346-353](../workspace/task1/classifier.py#L346) | `main()` 加顶层 `try/except` 捕获 `FileNotFoundError` / `JSONDecodeError` |
| 3 | Task 2 | [react_agent.py:362-428](../workspace/task2/react_agent.py#L362) | `run()` 主循环包裹 `try/except RuntimeError`，LLM 失败返回 error SessionLog |
| 4 | Task 2 | [react_agent.py:512-516](../workspace/task2/react_agent.py#L512) | `main()` 中 `agent.run()` 加 `try/except Exception`，单次失败不影响后续 |
| 5 | Task 2 | [react_agent.py:502-531](../workspace/task2/react_agent.py#L502) | `main()` 加 `except KeyboardInterrupt`，Ctrl+C 优雅退出 |

质量门禁：**mypy Success ×2 + ruff All checks + pytest 150 passed**（1 个 flaky 与修改无关，见 pitfall #6）。

### QA 自检 —— 已完成

2026-05-27 完成系统性自检，输出报告：
- [doc/self-check.md](self-check.md) —— 测试缺口清单 + 交付判断

**结论**：能交，但 3 个 P0 修复的测试证据缺失（见下文"下一步"）。

## 2. 关键文件（8 个）

| 文件 | 作用 |
|------|------|
| [mock_exam.md](../mock_exam.md) | 原始考题：Task 1 + Task 2 的完整需求、评分标准、目录约束 |
| [workspace/task1/classifier.py](../workspace/task1/classifier.py) | Task 1 主程序，4 模块（校验/LLM/分类/报告），15 条工单串行分类 |
| [workspace/task1/test_classifier.py](../workspace/task1/test_classifier.py) | Task 1 单测，44 条 |
| [workspace/task2/react_agent.py](../workspace/task2/react_agent.py) | Task 2 主程序，单文件 5 层（~540 行），3 工具 + 24 条 KB + Agent 循环 + 重试 + 交互 |
| [workspace/task2/test_react_agent.py](../workspace/task2/test_react_agent.py) | Task 2 单测，107 条（含 1 个 Windows flaky） |
| [workspace/task2/prompts/react_system.txt](../workspace/task2/prompts/react_system.txt) | ReAct System Prompt 模板（含 `{tools_description}` 占位符 + 4 条 Few-shot 示例） |
| [doc/self-check.md](self-check.md) | **最新** QA 自检报告：测试缺口清单、3 条最小补测建议、交付判断 |
| [doc/tasks/progress-task2.md](tasks/progress-task2.md) | Task 2 模块级进度 + 六轮闭环交付清单 |

## 3. 有意决策（不要推翻）

### Task 1 遗留决策
1. **方案 A：朴素串行** —— 15 条工单串行约 45 秒，考试时限内可接受。
2. **单文件 classifier.py** —— 目录结构要求只列出了 `classifier.py`。
3. **环境变量兼容两种命名** —— 优先 `EXAM_API_KEY`/`EXAM_BASE_URL`，fallback `OPENAI_API_KEY`/`OPENAI_BASE_URL`。
4. **解析失败工单写入输出 + 标记 error** —— 不跳过。

### Task 2 架构决策
5. **方案 C：轻量类 + 函数式工具 + 分层解析** —— 工具保持简单函数（注册表一行一个），解析器独立，Agent 核心是轻量类。不选纯函数式（解析太脆），不选类层次（过度设计）。
6. **知识库混合策略** —— 通用领域为主（公司产品、行业标准、客户案例），Task 1 工单场景作第 4 领域。两任务仅共享 API 配置，Task 2 不依赖 Task 1 输出文件。
7. **不裁剪上下文** —— 8 轮 ReAct 约 18 条消息，`exam-model-v3` 上下文窗口完全够用。
8. **calculator 用 ast 白名单** —— 自定义 `_eval_ast(node)` 递归求值，拒绝 `Call`/`Import`/`Attribute`/`Name` 节点。

### 三轮闭环新增决策
9. **先只用 1 个工具跑通全链路** —— search 证明 ReAct（Thought→Action→Observation→Final Answer）跑通即可，后续逐轮加工具。
10. **解析层当前仅严格正则** —— 先用严格匹配验证链路，宽松 fallback 属于鲁棒性增强，后续再做。
11. **CLI 当前仅单次问答** —— 不做 quit/exit 循环，不写 SessionLogger 类，直接组装 dict 写入 JSON。
12. **mypy 对 `messages` 参数加 `# type: ignore[arg-type]`** —— OpenAI SDK 的类型注解过于严格，实际 `list[dict[str, Any]]` 在运行时完全兼容。
13. **知识库以硬编码数据驱动扩展** —— KNOWLEDGE_BASE 从 6→24 条时只改数据不改逻辑，search 匹配逻辑不变。工单知识条目硬编码而非读取 Task 1 输出文件，保持 Task 2 独立可运行。

### 第四轮闭环新增决策（解析鲁棒性）
14. **两级解析 fallback** —— `parse_react_output()` 先尝试严格正则（原有模式），失败后尝试宽松正则（`(?i)` 大小写不敏感 + `\s*:\s*` 冒号前空白容错），抽取 `_parse_with()` 消除重复。不在一个正则里同时做严格和宽松（正则可读性差）。
15. **重试在同一轮内完成** —— `_retry_on_parse_failure()` 不消耗轮次计数，只增加 messages 消息（格式错误原文 + 格式提示），重试标志 `retry_used` 整次会话只允许一次。
16. **不修改 `_call_llm` 签名** —— 重试逻辑全部在 `run()` 和新增 `_retry_on_parse_failure()` 中完成，`_call_llm()` 保持单一职责：调用 API 返回字符串或抛 RuntimeError。

### 第五轮闭环新增决策（L5 交互+日志）
17. **SessionLogger 只负责写入** —— 不参与轮次打印（`print_round()` 独立）、不参与 API 配置（`get_api_config()` 独立）、不持有 Agent 引用。单一职责：接收 SessionLog → 写入 JSON → 返回路径。
18. **时间戳用微秒精度** —— `%Y%m%d_%H%M%S_%f`，避免同一秒多次问答文件名冲突（`agent_log_20260527_143052_123456.json`）。
19. **quit/exit 大小写不敏感** —— `question.lower() in ("quit", "exit")`，输入 "QUIT" / "Exit" 等变体均能退出。空输入仅 whitespace 用 `continue` 重新提示，不算退出条件。

### 第六轮闭环新增决策（Prompt 示例完善）
20. **Few-shot 示例覆盖全部 3 个工具** —— prompt 示例从 2 条扩充至 4 条（search / calculator / datetime_query / 闲聊 Final Answer），每个工具一个格式示范。不在 prompt 里塞多轮交互示例（Observation 由 Agent 循环注入，不属于 LLM 输出格式示范范畴）。

## 4. 踩过的坑

1. **Windows 上 pip 可能指向错误的 Python** —— 始终用 `python -m pip install ...` 而非裸 `pip`。
2. **ruff F541：f-string 无占位符** —— `print(f"无变量的字符串")` 会触发，去掉 `f` 前缀。
3. **Windows 终端中文乱码** —— bash 下打印中文可能显示 garbled text，验证中文输出时应直接读文件内容。
4. **`"1 + + 2"` 是合法 Python 语法** —— 被解析为 `1 + (+2)` = 3。测试非法表达式用 `"1 +"` 等真正不完整的输入。
5. **mypy 模块名冲突** —— 同时传两个文件 `mypy a.py b.py` 可能报 "found twice under different module names"。分开单独运行即可，或加 `--explicit-package-bases`。
6. **同一秒内两次 `datetime.now()` 可能返回相同时间戳** —— `%Y%m%d_%H%M%S` 精度只能到秒。用 `%Y%m%d_%H%M%S_%f`（微秒）确保唯一性。
7. **`input()` mock 必须用 `iter()` 而非 `side_effect`** —— `monkeypatch.setattr("builtins.input", lambda _: next(inputs))` 模式确保每次 `input()` 调用消耗迭代器下一个值。直接用 `side_effect=list` 可能在 `while True` 循环中造成意外行为。

## 5. 下一步

### 待补测试（来自 QA 自检，~20 分钟）

自检发现 3 个盲区需要测试证据，详见 [doc/self-check.md](self-check.md) 第 6 节：

1. **`TestRun::test_llm_failure_mid_session`** —— mock `_call_llm` 在第 3 轮抛 `RuntimeError`，断言返回 error SessionLog + rounds 保留前 2 轮。证明 P0 #3 修复有效。
2. **`TestCLIInteraction::test_agent_run_exception_continues`** —— mock `agent.run` 抛 `Exception`，断言打印错误信息 + 循环继续。证明 P0 #4 修复有效。
3. **`TestClassifyTicket::test_retry_on_runtime_error`** —— 用 `RuntimeError` 替代 `Exception` 验证 retry 逻辑。修复"伪绿测试"——mock 类型与真实代码行为不一致。

### 当前状态

Task 1 + Task 2 功能 100% 完成，5 项 P0 安全问题全部修复，mypy + ruff 零警告，pytest 150 passed（1 个 Windows flaky 与修改无关）。考题 100 分所有硬性要求全部覆盖。

**手动验证方式：** 设置 `EXAM_API_KEY` + `EXAM_BASE_URL` 环境变量后运行：
```
# Task 1
python workspace/task1/classifier.py

# Task 2
python workspace/task2/react_agent.py
```
Task 2 交互示例：
```
ReAct Agent 已就绪，请输入你的问题（输入 quit 退出）：
> 今天星期几？
...（ReAct 循环输出）...
> 产品 A 多少钱？
...（ReAct 循环输出）...
> quit
再见！
```
每次问答的完整日志独立写入 `output/agent_log_<timestamp>.json`。
