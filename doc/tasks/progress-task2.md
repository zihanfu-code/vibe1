# 任务二总体进度

## 模块完成状态

- [x] **数据结构模块**（`L1 data-structures`）—— [子任务](task2-data-structures.md) —— 3 个子任务 ✅ 全部完成
- [x] **工具模块**（`L2 tools`）—— [子任务](task2-tools.md) —— 5/5 子任务完成（search + calculator + datetime_query + 知识库 24 条 + 工单摘要）
- [x] **解析模块**（`L3 parser`）—— [子任务](task2-parser.md) —— 3/3 子任务完成（严格正则 + 宽松 fallback + _parse_with 抽取）
- [x] **Agent 模块**（`L4 agent`）—— [子任务](task2-agent.md) —— 7/7 子任务完成（含 _retry_on_parse_failure 重试机制）
- [x] **CLI + 日志模块**（`L5 cli-logger`）—— [子任务](task2-cli-logger.md) —— 5/5 子任务完成（SessionLogger 类 + quit/exit 交互循环）

## 执行顺序

```
Phase 1: L1 数据结构                    ✅ 完成
           ↓
Phase 2: L2 工具 + L3 解析              ✅ 最小闭环完成（search 仅严格正则）
           ↓
Phase 3: L4 Agent 层                    ✅ 最小闭环完成（run 循环 + 工具执行 + 错误处理）
           ↓
Phase 4: L5 CLI + 日志                  ✅ 最小闭环完成（单次问答 + JSON 日志 + print_round）
```

## 依赖关系图

```
                  L1 数据结构 ✅
                      │
          ┌───────────┼───────────┐
          │           │           │
          ▼           ▼           │
     L2 工具层 ✅  L3 解析层 ✅    │
          │           │           │
          └───────────┼───────────┘
                      │
                      ▼
               L4 Agent 层 ✅
                      │
                      ▼
              L5 CLI + 日志 ✅
```

## 质量门禁

| 检查 | 目标 | 结果 |
|------|------|------|
| pytest | 全部通过 | ✅ 107 passed |
| mypy | no issues | ✅ Success |
| ruff | All checks passed | ✅ All checks passed |

## 第二轮闭环已完成内容（工具补齐）

在最小闭环基础上新增：

- L2：`calculator()`（ast 安全求值，拒绝 Call/Import/Attribute/Name 节点）+ `_eval_ast()`（递归求值 + 白名单运算符）+ `datetime_query()`（today / weekday / days_until）
- `TOOL_REGISTRY` 扩充至 3 个工具（search + calculator + datetime_query）
- 新增 22 条 pytest 测试（calculator 安全边界 + datetime_query 日期逻辑 + 集成测试）

## 最小闭环已完成内容（第一轮）

- L1：3 个 TypedDict（`ToolEntry`、`RoundRecord`、`SessionLog`）
- L2：`search()` + 6 条知识库（3 领域：公司产品、行业标准、客户案例）+ `TOOL_REGISTRY`
- L3：`parse_react_output()` 严格正则匹配（Thought / Action / Action Input / Final Answer）
- L4：`ReActAgent` 类 —— `__init__`、`_call_llm`（超时/API异常处理）、`_execute_tool`（未知工具/异常处理）、`run()`（主循环 + 超轮 timeout + 解析失败 error）
- L5：`get_api_config()`（EXAM_ 优先 → OPENAI_ fallback）、`print_round()`、`main()`（单次问答）、JSON 日志写入
- 外部文件：`prompts/react_system.txt`（含 {tools_description} 占位符）

## 第四轮闭环已完成内容（解析鲁棒性）

在第三轮基础上补齐考题要求的容错机制：

- L3：新增 4 个宽松正则（`(?i)` 大小写不敏感 + `\s*:\s*` 冒号前空白容错），抽取 `_parse_with()` 消除严格/宽松重复代码，`parse_react_output()` 改为严格 → 宽松两级 fallback
- L4：新增 `_retry_on_parse_failure()` 方法 —— 解析失败时追加格式提示消息，重调 LLM（最多 1 次）
- L4：`run()` 主循环中：严格+宽松都失败且 `retry_used=False` → 触发重试，重试后仍失败 → error
- 重试在同一轮内完成，不消耗额外轮次
- 新增 14 条 pytest 测试（`TestParseLoose` 8 条 + `TestRunRetry` 6 条）

## 第五轮闭环已完成内容（L5 交互+日志）

在第四轮基础上补齐考题要求的 CLI 交互和日志管理：

- L5：新增 `SessionLogger` 类 —— `__init__(output_dir)` / `save(session) -> str`，封装日志写入路径、微秒时间戳、写入失败不抛异常
- L5：`main()` 改为 `while True` 交互循环 —— `quit`/`exit`（大小写不敏感）退出、空输入重新提示、每次会话独立写日志
- 时间戳格式由 `%Y%m%d_%H%M%S` 升级为 `%Y%m%d_%H%M%S_%f`（微秒精度），解决同一秒多次写入文件名冲突
- 新增 11 条 pytest 测试（`TestSessionLogger` 6 条 + `TestCLIInteraction` 5 条）

## 第六轮闭环已完成内容（Few-shot 示例完善）

在第五轮基础上补齐 Prompt 工程优化：

- `prompts/react_system.txt`：新增 2 条 Few-shot 示例（calculator + datetime_query），覆盖全部 3 个工具
- 示例总数：2 → 4（search / calculator / datetime_query / 闲聊 Final Answer）
- 新增 5 条 pytest 测试（`TestSystemPrompt`：验证各工具示例存在 + 占位符替换正确）

## 明确延后

（无——Task 2 全部完成）
