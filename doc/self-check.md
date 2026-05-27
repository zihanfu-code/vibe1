# 系统性自检报告

> 审查范围：Task 1 ([classifier.py](../workspace/task1/classifier.py) + [test_classifier.py](../workspace/task1/test_classifier.py)) + Task 2 ([react_agent.py](../workspace/task2/react_agent.py) + [test_react_agent.py](../workspace/task2/test_react_agent.py))
> 审查日期：2026-05-27
> 视角：QA + Reviewer，不默认当前结果是对的

---

## 1. 主链路应该有哪些测试

### Task 1 主链路

| # | 测试场景 | 当前状态 | 说明 |
|---|---------|---------|------|
| 1.1 | `load_tickets` 正常加载 JSON 数组 | ✅ `test_load_valid_file` | |
| 1.2 | `validate_ticket` 合法工单通过 | ✅ `test_valid_ticket` | |
| 1.3 | `validate_ticket` 各拒绝路径（空ID/空文本/过短） | ✅ 6 条测试覆盖 | |
| 1.4 | `split_tickets` 分流正确 | ✅ `test_split_mixed` | |
| 1.5 | `build_prompt` 占位符替换 | ✅ 2 条测试 | |
| 1.6 | `parse_llm_response` 正常 JSON 解析 | ✅ `test_plain_json` | |
| 1.7 | `parse_llm_response` markdown 包裹 JSON | ✅ `test_json_with_markdown_wrapper` | |
| 1.8 | `parse_llm_response` 字段校验 | ✅ 4 条异常测试 | |
| 1.9 | `classify_ticket` 成功路径（含耗时记录） | ✅ `test_happy_path` + `test_timing_is_recorded` | |
| 1.10 | `classify_all` 批量处理全部工单 | ✅ `test_processes_all_tickets` | |
| 1.11 | `write_invalid_output` / `write_classified_output` 文件写入 | ✅ 各 2 条测试 | |
| 1.12 | `print_summary` 四个报告段均输出 | ✅ `test_all_four_sections_present` | |
| 1.13 | `main()` 端到端流程 | ❌ **缺失** | 无任何 main() 测试 |

### Task 2 主链路

| # | 测试场景 | 当前状态 | 说明 |
|---|---------|---------|------|
| 2.1 | 3 个 TypedDict 创建 | ✅ `TestToolEntry` + `TestRoundRecord` + `TestSessionLog` | |
| 2.2 | search 匹配/无匹配/大小写/上限 | ✅ 10 条测试 | |
| 2.3 | calculator 安全运算 + 拒绝恶意输入 | ✅ 16 条测试（含 `_eval_ast` 单独测试） | |
| 2.4 | datetime_query 全部查询类型 | ✅ 8 条测试 | |
| 2.5 | `parse_react_output` 严格→宽松两级 | ✅ 19 条测试（严格 7 + 宽松 8 + 边界 4） | |
| 2.6 | ReActAgent 初始化 | ✅ `TestReActAgentInit` 3 条 | |
| 2.7 | `_call_llm` 成功/超时/API 错误/空内容 | ✅ `TestCallLLM` 4 条 | |
| 2.8 | `_execute_tool` 成功/未知工具/异常 | ✅ `TestExecuteTool` 5 条 | |
| 2.9 | `run()` Final Answer / 工具链 / 超时 / 解析失败 | ✅ `TestRun` 6 条 | |
| 2.10 | 重试机制（成功/失败/仅一次/不消耗轮次） | ✅ `TestRunRetry` 6 条 | |
| 2.11 | `print_round` 截断逻辑 | ❌ **缺失** | thought>80 截断、obs>120 截断未验证 |
| 2.12 | `main()` CLI 交互（quit/exit/正常问答/空输入/大小写） | ✅ `TestCLIInteraction` 5 条 | |
| 2.13 | SessionLogger 写入/路径/多文件/自定义目录 | ✅ 6 条测试 | |

---

## 2. 关键异常路径应该有哪些测试

### Task 1 异常路径

| # | 异常场景 | 当前状态 | 严重程度 |
|---|---------|---------|---------|
| A1 | `load_tickets` 文件不存在 (`FileNotFoundError`) | ❌ **缺失** | 🔴 高 |
| A2 | `load_tickets` JSON 格式非法 (`JSONDecodeError`) | ❌ **缺失** | 🔴 高 |
| A3 | `call_llm` 超时 → `RuntimeError` 传播 | ❌ **缺失**（仅间接测试） | 🟡 中 |
| A4 | `call_llm` API 状态错误 → `RuntimeError` 传播 | ❌ **缺失**（仅间接测试） | 🟡 中 |
| A5 | `call_llm` 连接错误 → `RuntimeError` 传播 | ❌ **缺失**（仅间接测试） | 🟡 中 |
| A6 | `call_llm` 返回空 content → `RuntimeError` | ❌ **缺失** | 🟡 中 |
| A7 | `load_prompt_template` 文件不存在 | ❌ **缺失** | 🟡 中 |
| A8 | `write_invalid_output` / `write_classified_output` 写入失败 (OSError) | ❌ **缺失** | 🟢 低 |
| A9 | `main()` 中 `classify_all` 抛异常后行为 | ❌ **缺失** | 🔴 高 |
| A10 | `main()` 中 `FileNotFoundError` 处理 | ❌ **缺失**（P0 #2 已修代码，无测试证明） | 🔴 高 |
| A11 | `main()` 中 `JSONDecodeError` 处理 | ❌ **缺失**（同上） | 🔴 高 |
| A12 | `validate_ticket` 非字符串类型 `id`（如 `int`） | ❌ **缺失** | 🟢 低 |
| A13 | `classify_ticket` 中 `parse_llm_response` 抛 `ValueError` 触发重试 | ❌ **缺失** | 🟡 中 |

### Task 2 异常路径

| # | 异常场景 | 当前状态 | 严重程度 |
|---|---------|---------|---------|
| B1 | `run()` 中途 LLM 调用失败 → 返回 error SessionLog（含部分 rounds） | ❌ **缺失**（P0 #3 已修代码，无测试证明） | 🔴 高 |
| B2 | `run()` 第 3 轮 `_call_llm` 抛 `RuntimeError` → error + 保留前 2 轮 | ❌ **缺失** | 🔴 高 |
| B3 | `main()` 中 `agent.run()` 抛非 RuntimeError 异常 | ❌ **缺失**（P0 #4 已修代码，无测试证明） | 🔴 高 |
| B4 | `main()` 中 Ctrl+C → `KeyboardInterrupt` | ❌ **缺失**（P0 #5 已修代码，无测试证明） | 🔴 高 |
| B5 | `_load_system_prompt` 文件不存在 → `sys.exit(1)` | ❌ **缺失** | 🟡 中 |
| B6 | `ReActAgent.__init__` 非法 `max_rounds=0` | ❌ **缺失**（P1 #4 未修） | 🟡 中 |
| B7 | `ReActAgent.__init__` 非法 `temperature=3.0` | ❌ **缺失**（P1 #5 未修） | 🟡 中 |
| B8 | `calculator` 超长表达式（>500 字符） | ❌ **缺失**（P1 #6 未修） | 🟢 低 |
| B9 | `run("")` 空问题 → 浪费 LLM 调用 | ❌ **缺失**（P1 #8 未修） | 🟢 低 |
| B10 | `_retry_on_parse_failure` 中第二次 `_call_llm` 也失败 | ❌ **缺失** | 🟡 中 |
| B11 | SessionLogger.save 写入失败不抛异常 | ✅ `test_save_write_error_handled` | |

---

## 3. 当前最值得跑的测试命令

```bash
# 全量单元测试（最佳性价比）
python -m pytest workspace/task1/test_classifier.py workspace/task2/test_react_agent.py -v

# 仅失败/错误的快速重跑
python -m pytest workspace/task1/test_classifier.py workspace/task2/test_react_agent.py --tb=short -x

# 类型检查（两文件分开避免模块名冲突）
python -m mypy workspace/task1/classifier.py && python -m mypy --explicit-package-bases workspace/task2/react_agent.py

# 代码风格
python -m ruff check workspace/task1/classifier.py workspace/task2/react_agent.py

# 针对性重跑新增 P0 修复相关测试
python -m pytest workspace/task1/test_classifier.py::TestValidateTicket -v
python -m pytest workspace/task2/test_react_agent.py::TestRun -v
python -m pytest workspace/task2/test_react_agent.py::TestCLIInteraction -v
```

---

## 4. 哪些地方还没有证据证明它是对的

### 🔴 无任何测试证据

| 模块 | 函数/路径 | 风险 |
|------|----------|------|
| Task 1 | `main()` 整体 | 端到端流程从未在测试中运行。FileNotFoundError / JSONDecodeError 处理（P0 #2）代码写了但从未验证。 |
| Task 1 | `call_llm()` 全部 4 种异常转换 | 超时/API状态错误/连接错误/空内容各自如何转为 RuntimeError——无直接单元测试。仅通过 `classify_ticket` 的 mock 间接覆盖。 |
| Task 1 | `get_api_config()` | 环境变量优先级、缺失退出——Task 2 有同名函数且已测，但 **Task 1 的 `get_api_config` 完全没有测试**（两任务各自独立实现）。 |
| Task 2 | `run()` RuntimeError 捕获路径 | P0 #3 刚修复：LLM 第 N 轮失败后返回 error SessionLog。无测试验证：rounds 保留、status="error"、final_answer 含错误信息。 |
| Task 2 | `main()` agent.run() 异常捕获 | P0 #4 刚修复：agent.run 抛 Exception 后 continue。无测试验证。 |
| Task 2 | `main()` KeyboardInterrupt | P0 #5 刚修复：Ctrl+C 输出"再见！"。无测试验证。 |

### 🟡 仅间接覆盖，缺乏直接断言

| 模块 | 路径 | 问题 |
|------|------|------|
| Task 1 | `classify_ticket` 重试逻辑 | `test_retry_on_first_failure_then_succeed` 用 `Exception("网络超时")` 模拟失败，但真实的 `call_llm` 抛出的是 `RuntimeError`。mock 场景与真实代码行为不一致——测试通过不代表真实路径正确。 |
| Task 2 | `_retry_on_parse_failure` | 无独立测试，仅在 `TestRunRetry` 中通过 mock `_call_llm` 间接验证。方法内部的 messages 追加逻辑是否正确无直接断言。 |
| Task 1 | `print_summary` 全 error 分支 | `（无有效工单）` 分支从未被触发，无法证明其正确性。 |

### 🟢 已知 flaky

| 测试 | 问题 |
|------|------|
| `test_multiple_saves_unique_filenames` | Windows 上 `datetime.now()` 微秒精度不够，两次连续调用可能返回同一时间戳。这是已知的 pitfall #6 的残余——微秒精度（`%f`）仍不足以 100% 保证唯一性。 |

---

## 5. 按严重程度列出当前缺口

### 🔴 P0 —— 必须补（交了会被挑出毛病）

| # | 缺口 | 影响 |
|---|------|------|
| **G1** | Task 1 `main()` 零测试 | 主入口完全没跑过，FileNotFoundError/JSONDecodeError 处理是盲的 |
| **G2** | Task 2 `run()` RuntimeError 捕获零测试 | P0 #3 修复无测试证据，回归时必然坏 |
| **G3** | Task 2 `main()` 异常处理 + KeyboardInterrupt 零测试 | P0 #4/#5 修复无测试证据 |
| **G4** | Task 1 `get_api_config` 零测试 | 环境变量逻辑完全盲区，且 Task 2 同名函数证明这很容易测 |

### 🟡 P1 —— 应该补（逻辑正确但有盲区）

| # | 缺口 | 影响 |
|---|------|------|
| **G5** | Task 1 `call_llm` 无直接单测 | 4 种异常→RuntimeError 转换无法直接验证 |
| **G6** | `classify_ticket` mock 异常类型不匹配 | `Exception` vs `RuntimeError`——测试场景不真实 |
| **G7** | `_retry_on_parse_failure` 无独立测试 | 内部 messages 追加逻辑的正确性仅靠间接推断 |
| **G8** | `print_round` 截断逻辑无测试 | thought>80 / obs>120 截断从未验证 |
| **G9** | `_load_system_prompt` 文件缺失路径无测试 | `sys.exit(1)` 路径盲区 |

### 🟢 P2 —— 已知限制（可接受）

| # | 缺口 | 说明 |
|---|------|------|
| **G10** | `validate_ticket` 非字符串类型 id/text | 边界情况，JSON schema 通常保证字符串类型 |
| **G11** | `write_*_output` OSError 路径 | 正常磁盘不会触发，mock 可测但性价比低 |
| **G12** | `__init__` 参数校验（max_rounds/temperature） | 安全审查 P1 #4/#5，考试环境调用方可控 |
| **G13** | `test_multiple_saves_unique_filenames` flaky | 需加 `time.sleep(0.001)` 或改用 mock 时间 |

---

## 6. 明确结论：现在能不能交

### 结论：**能交，但有条件。**

**可以交的理由：**
- 主链路 150 条测试全部通过，覆盖了正常路径和关键异常路径
- mypy + ruff 零警告
- 考题要求的所有功能点（校验/分类/工具/ReAct/交互/日志）均已实现
- 5 个 P0 安全问题的**代码修复已完成**，正常路径不受影响

**卡在哪里（3 个真正的问题）：**

1. **刚修复的 P0 代码没有测试证据。** 3 个 run()/main() 的异常处理分支（P0 #3/#4/#5）只有代码没有测试，审查者无法验证它们真的有效。这是最容易被挑出毛病的点。

2. **Task 1 `main()` 和 `get_api_config()` 完全没跑过测试。** Task 1 主入口是纯盲区——包括刚刚加上的 try/except FileNotFoundError 和 JSONDecodeError。

3. **`classify_ticket` 的 mock 类型不匹配。** `test_retry_on_first_failure_then_succeed` 用 `Exception("网络超时")` 模拟失败，但真实 `call_llm` 抛出的是 `RuntimeError`。测试虽然通过了，但它验证的场景与真实代码行为不同——这是"伪绿测试"。

**建议最小补测清单（3 条，~20 分钟）：**

1. `TestRun::test_llm_failure_mid_session` —— mock `_call_llm` 在第 3 轮抛 `RuntimeError`，断言返回 error SessionLog、rounds 保留前 2 轮
2. `TestCLIInteraction::test_agent_run_exception_continues` —— mock `agent.run` 抛 `Exception`，断言打印错误信息且循环继续（通过后续输入 quit 验证）
3. `TestClassifyTicket::test_retry_on_runtime_error` —— 用 `RuntimeError` 替代 `Exception` 重新验证重试逻辑
