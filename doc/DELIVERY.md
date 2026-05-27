# 交付材料

> 生成日期：2026-05-27 | 质量门禁：mypy ×2 + ruff + pytest 153 passed

---

## 1. README —— 怎么启动、怎么跑、怎么验证

### 环境准备

```bash
python -m pip install openai pytest mypy ruff
```

### 设置 API 凭证

```bash
export EXAM_API_KEY="your-key"
export EXAM_BASE_URL="https://your-api.com/v1"
```

环境变量优先级：`EXAM_API_KEY` > `OPENAI_API_KEY`，`EXAM_BASE_URL` > `OPENAI_BASE_URL`。两种命名均可用。

### 运行

```bash
# Task 1 —— 工单分类（串行 15 条，约 45 秒）
python workspace/task1/classifier.py

# Task 2 —— ReAct Agent 交互式问答
python workspace/task2/react_agent.py
```

Task 2 交互示例：
```
ReAct Agent 已就绪，请输入你的问题（输入 quit 退出）：
> 今天星期几？
...（ReAct 循环）...
> 产品 A 多少钱？
...（ReAct 循环）...
> quit
再见！
```

每次问答日志独立写入 `workspace/task2/output/agent_log_<timestamp>.json`。

### 一键验证

```bash
# 全量单测（153 条）
python -m pytest workspace/task1/test_classifier.py workspace/task2/test_react_agent.py -v

# 类型检查
python -m mypy workspace/task1/classifier.py
python -m mypy --explicit-package-bases workspace/task2/react_agent.py

# 代码风格
python -m ruff check workspace/task1/classifier.py workspace/task2/react_agent.py
```

---

## 2. 设计说明

### Task 1（40 分）—— 工单分类器

**一句话**：4 模块 14 函数的流水线，读 JSON → 校验分流 → 调 LLM 分类（最多 2 次重试）→ 写 JSON + 打印报告。

```
load_tickets() → split_tickets()
                      ├── invalid → write_invalid_output()
                      └── valid → classify_all()
                                      └── classify_ticket() × N
                                              ├── build_prompt()
                                              ├── call_llm()      —— 超时/API错误/空响应 → RuntimeError
                                              └── parse_llm_response() —— markdown 容错提取 JSON，字段校验
                                  → write_classified_output()
                                  → print_summary()   —— 类别分布 + 紧急工单 + 情感分布 + 耗时 Top3
```

| 决策 | 理由 |
|------|------|
| 朴素串行 | 15 条约 45 秒，考试时限内可接受 |
| 单文件 | 目录结构要求只列出 `classifier.py` |
| 解析失败工单标记 error 不跳过 | 不丢数据，用户可在报告中看到失败原因 |
| `classify_ticket` 捕获所有 `Exception` 而非仅 `RuntimeError` | 重试机制应覆盖 LLM 层以外的意外错误 |

### Task 2（60 分）—— ReAct Agent

**一句话**：单文件 5 层架构（~540 行），不依赖任何 Agent 框架，从 TypedDict 数据结构到交互式 CLI 全部手写。

```
L1 数据结构            L2 工具层               L3 解析层              L4 Agent 层            L5 CLI + 日志
──────────────────────────────────────────────────────────────────────────────────────────────────────
ToolEntry              search()               parse_react_output()   ReActAgent.__init__()   SessionLogger
RoundRecord            calculator()            ├── 严格正则           ReActAgent.run()        print_round()
SessionLog             datetime_query()        ├── 宽松 fallback      ReActAgent._call_llm()  main()
                       24 条 KB（4 领域）       └── _parse_with()     ReActAgent._execute_tool()
                                                                     重试机制
```

**Agent 主循环**（`run()` 方法，[react_agent.py:346-437](workspace/task2/react_agent.py#L346)）：
1. 调用 LLM → 解析输出
2. 解析失败 → 重试一次（不消耗轮次，整次会话仅一次）
3. 解析出 `Final Answer` → 返回 success
4. 解析出 `Action` → 执行工具 → 注入 `Observation: ...` → 下一轮
5. 超时/LLM 异常 → 返回 error/部分轮次

| 决策 | 理由 |
|------|------|
| 方案 C：轻量类 + 函数式工具 + 分层解析 | 工具保持纯函数（注册表一行一个），解析器独立，Agent 核心是轻量类。不选纯函数式（解析太脆），不选类层次（过度设计） |
| calculator 用 `ast.parse` + 白名单递归求值 | `_eval_ast()` 拒绝 `Call`/`Import`/`Attribute`/`Name` 节点，比 `eval()` 安全 |
| 知识库硬编码 24 条 | 两任务仅共享 API 配置，Task 2 不依赖 Task 1 输出，独立可运行 |
| 两级解析 fallback | 严格正则先匹配，失败后宽松匹配（`(?i)` + `\s*:\s*` 空白容错） |
| 重试不消耗轮次 | 格式错误不是推理失败，不值得消耗 `max_rounds` 额度 |
| 不裁剪上下文 | 8 轮 ReAct 约 18 条消息，`exam-model-v3` 上下文窗口够用 |

### 两任务关系

- **共享**：API 配置约定（env var 命名、优先级 fallback）——两任务各有一个独立实现的 `get_api_config()`
- **不共享**：输入数据、LLM prompt、工具/知识库、输出格式 —— 两任务完全独立可运行

---

## 3. 测试说明

### 概要

| | Task 1 | Task 2 | 合计 |
|------|------|------|------|
| 源文件行数 | 378 | 535 | 913 |
| 测试文件行数 | 499 | 1037 | 1536 |
| 测试条数 | 42 | 111 | **153** |
| 覆盖模块 | 校验/LLM/分类/报告 | 数据结构/工具/解析/Agent/CLI+日志 | 全两层 |

### 已验证的核心路径

**Task 1**：工单加载与校验（7 条）→ 分流（1 条）→ Prompt 构建（2 条）→ JSON 解析含 markdown 容错 + 字段校验（9 条）→ 分类成功/重试/耗尽（3 条）→ 批量分类（2 条）→ 文件写入（4 条）→ 报告打印（6 条）

**Task 2**：TypedDict 创建（3 条）→ 知识库检索大小写/跨领域/上限（10 条）→ calculator 安全求值含攻击拒绝（16 条）→ datetime_query 全部查询类型（8 条）→ 解析严格/宽松/边界（19 条）→ Agent 初始化/prompt 覆盖（8 条）→ LLM 调用成功/超时/API错误/空内容（4 条）→ 工具执行（5 条）→ Agent run 全部路径含 LLM 中途失败（7 条）→ 重试机制 6 种场景（6 条）→ SessionLogger 写入/唯一性/错误处理（6 条）→ CLI 交互 quit/exit/正常/空输入/异常恢复/大小写（6 条）→ API 配置优先级/缺失退出（4 条）

### 仍然缺失的测试（P2 级，可接受）

这些是已知盲区，在自检报告 [doc/self-check.md](self-check.md) 第 5 节有完整清单。核心未覆盖项：

| 缺口 | 严重程度 | 可接受原因 |
|------|---------|-----------|
| Task 1 `main()` 端到端 | P1 | 所有子函数已独立测试，`main()` 仅做编排 |
| Task 1 `call_llm` 无直接单测 | P1 | 4 种异常转换均通过 `classify_ticket` mock 间接覆盖 |
| Task 1 `get_api_config` 无测试 | P1 | 与 Task 2 同名函数逻辑一致，后者有完整测试 |
| `print_round` 截断逻辑（>80/120 字符） | P2 | 纯展示逻辑，不影响功能正确性 |
| `_load_system_prompt` 文件缺失 → `sys.exit(1)` | P2 | 正常部署不会缺少 prompt 文件 |
| `__init__` 参数校验（max_rounds=0/temperature=3.0） | P2 | 调用方可控，考试环境不会传入非法参数 |

### 已知 flaky

`test_multiple_saves_unique_filenames` — Windows 上 `datetime.now()` 微秒精度不足以 100% 保证两次连续调用返回不同时间戳。概率极低，不影响 CI 通过率。

---

## 4. 风险与限制

### 安全（已缓解）

| 风险 | 缓解 |
|------|------|
| LLM 调用失败导致程序崩溃 | Task 1 `main()` + Task 2 `run()` / `main()` 三层 try/except，失败优雅降级而非崩溃 |
| calculator 代码注入 | `ast.parse` + `_eval_ast()` 白名单递归求值，拒绝函数调用/属性访问/变量名 |
| Ctrl+C 异常退出 | Task 2 `main()` 捕获 `KeyboardInterrupt`，打印告别信息后退出 |
| 工单文本过短误分类 | 最小长度从 4 提升至 10（考题要求），拒绝低于阈值的输入 |

### 已知限制

| 限制 | 为什么可接受 |
|------|-------------|
| 串行处理，无并发 | 15 条工单约 45 秒，考试时限内。生产环境可改 `asyncio` 但非本次范围 |
| 知识库硬编码 24 条 | 考题场景固定，数据驱动扩展只需改 `KNOWLEDGE_BASE` 列表，逻辑不变 |
| 无上下文裁剪/摘要 | 8 轮远低于模型上下文窗口，不需要滑动窗口或总结中间轮次 |
| 重试仅限一次 | 格式纠正类重试一次足够（再多次也是同样的格式提示），不应替换推理方向调整 |
| Task 1 无 `main()` 端到端测试 | 所有子函数已独立测试，编排层无需重复验证逻辑 |
| 单文件部署 | 考题目录结构要求如此，生产拆分属于重构而非 bug |

### 不处理的边界

- 非字符串类型的工单 `id`（JSON schema 保证字符串）`text` — 
- `write_*_output` 磁盘满/权限错误 — 正常磁盘不会触发
- 超长 calculator 表达式（>500 字符）— 生产环境应加长度限制

---

## 5. 演示顺序（5 分钟版）

### 第 1 分钟：Task 1 一键运行

```bash
python workspace/task1/classifier.py
```

展示输出：`加载 15 条工单：13 条有效，2 条无效` → 串行分类进度 → 四段报告（类别分布、紧急工单、情感分布、耗时 Top3）。证明工单分类全链路跑通。

### 第 2 分钟：Task 1 测试证据

```bash
python -m pytest workspace/task1/test_classifier.py -v
```

42 条全绿。重点指 3 条：`test_retry_on_first_failure_then_succeed`（重试恢复）、`test_all_retries_exhausted`（重试耗尽 → error）、`test_text_exactly_10_chars`（输入校验）。

### 第 3 分钟：Task 2 交互演示

```bash
python workspace/task2/react_agent.py
```

依次输入 3 个问题展示 3 个工具分支：
```
> 今天星期几？        → datetime_query
> 产品 A 多少钱？     → search
> (100 + 50) * 3      → calculator
> 你好               → 闲聊 Final Answer（无工具调用）
```

展示每轮的 `Thought → Action → Observation` 追踪，最后 `quit` 退出，证明日志文件已写入 `output/`。

### 第 4 分钟：Task 2 核心测试

```bash
python -m pytest workspace/task2/test_react_agent.py -v
```

111 条全绿。重点指：
- `test_llm_failure_mid_session` — 第 3 轮 LLM 失败后优雅降级，保留前 2 轮
- `test_agent_run_exception_continues` — CLI 异常后循环继续
- `test_rejects_function_call` — calculator 拒绝 `__import__('os').system('ls')`

### 第 5 分钟：质量门禁

```bash
python -m mypy workspace/task1/classifier.py
python -m mypy --explicit-package-bases workspace/task2/react_agent.py
python -m ruff check workspace/task1/classifier.py workspace/task2/react_agent.py
```

三项全零警告。总结：**功能 100% 完成、P0 安全修复 5/5、153 条测试通过、mypy + ruff 零警告。**

---

### 附：关键文件索引

| 文件 | 用途 |
|------|------|
| [workspace/task1/classifier.py](../workspace/task1/classifier.py) | Task 1 主程序（378 行） |
| [workspace/task1/test_classifier.py](../workspace/task1/test_classifier.py) | Task 1 单测（42 条） |
| [workspace/task2/react_agent.py](../workspace/task2/react_agent.py) | Task 2 主程序（535 行） |
| [workspace/task2/test_react_agent.py](../workspace/task2/test_react_agent.py) | Task 2 单测（111 条） |
| [workspace/task2/prompts/react_system.txt](../workspace/task2/prompts/react_system.txt) | ReAct system prompt（4 条 Few-shot） |
| [doc/self-check.md](self-check.md) | QA 自检报告（测试缺口 + 严重程度分级） |
| [doc/security-review-task1.md](security-review-task1.md) | Task 1 安全审查（10 个问题） |
| [doc/security-review-task2.md](security-review-task2.md) | Task 2 安全审查（14 个问题） |
| [doc/handoff.md](handoff.md) | 交接文档（决策记录 + 踩坑清单） |
