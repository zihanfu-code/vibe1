# 问题定义 —— 任务二：迷你 ReAct Agent

## 1. 最终交付物

- 一个可运行的 Python 脚本 `workspace/task2/react_agent.py`
- 配套文件 `workspace/task2/prompts/react_system.txt`（ReAct System Prompt 模板）
- 启动后进入 CLI 交互循环：
  - 用户输入问题 → Agent 通过"思考→行动→观察"循环自主推理 → 输出 Final Answer
  - 过程中逐轮打印 Thought / Action / Action Input / Observation
  - 输入 `quit` 或 `exit` 退出
- 每次会话生成完整日志：`output/agent_log_<timestamp>.json`，记录每轮完整信息

## 2. 硬约束

- Python 3.10+，只允许使用标准库 + `openai` + `httpx` + `pydantic`
- **禁止使用任何 Agent 框架**（LangChain、AutoGPT 等），必须从零手写 ReAct 循环
- LLM API 从环境变量 `EXAM_API_KEY` 和 `EXAM_BASE_URL` 读取，模型 `exam-model-v3`，温度 0.3
- 不得 `pip install` 额外包
- **最多迭代 8 轮**，超轮未给出 Final Answer 则强制终止并输出 `[超时] 未能得出结论`
- LLM 输出格式无法解析时最多**重试 1 次**
- `calculator` 工具**禁止使用 `eval()`**，必须用 `ast` 模块安全解析
- 3 个工具（search / calculator / datetime_query）均为独立 Python 函数
- 内置知识库至少 **20 条记录**，覆盖 **3 个以上领域**，硬编码在代码中
- 工具系统与 Agent 核心逻辑解耦，添加新工具只需在注册表中加一行
- 目录结构必须符合：
  ```
  workspace/task2/
  ├── react_agent.py
  ├── prompts/
  │   └── react_system.txt
  ├── output/
  │   └── agent_log_<timestamp>.json
  ```

## 3. 隐含要求

- Prompt 必须明确定义输出格式（`Thought:` / `Action:` / `Action Input:` / `Final Answer:`），LLM 不遵循格式时要有容错恢复
- `search` 的子串匹配要处理大小写、部分匹配等基本模糊性
- `calculator` 需处理除零、非法表达式、超大数等边界情况
- `datetime_query` 的 `days_until` 需正确计算跨月/跨年的天数差
- 空输入或纯闲聊问题（无需工具即可回答）应优雅处理，Agent 可直接输出 Final Answer
- Agent 调用不存在的工具时应有明确错误提示，不应崩溃
- 日志格式统一、可读、含时间戳
- Task 2 与 Task 1 仅共享 API 配置（环境变量、模型名），不依赖 Task 1 的输出文件

## 4. 什么叫完成（验收条件）

- [ ] `python react_agent.py` 启动 CLI，可交互输入问题并得到回答
- [ ] 单轮工具调用（如"今天星期几"）正常返回
- [ ] 多步推理问题（如"搜索 X 和 Y，用计算器算它们的差值"）经过 Thought→Action→Observation 多轮循环后给出正确答案
- [ ] 每轮打印 Thought / Action / Action Input / Observation 完整过程
- [ ] Final Answer 前不超过 8 轮；超过则输出 `[超时] 未能得出结论`
- [ ] LLM 格式错乱时重试 1 次，仍失败则优雅降级
- [ ] `calculator` 使用 `ast` 安全解析，不调用 `eval()`
- [ ] 不存在的工具调用有错误处理，不崩溃
- [ ] `quit` / `exit` 正常退出
- [ ] 日志文件写入 `output/agent_log_<timestamp>.json`，内容完整可追溯
- [ ] 代码有关键类型注解，工具注册表可扩展

## 5. 最容易翻车的风险点

1. **ReAct Prompt 格式设计是核心难点** —— LLM 能否稳定输出 `Thought:` / `Action:` / `Action Input:` / `Final Answer:` 取决于 Prompt 质量。格式定义不清晰会导致解析频繁失败，重试耗尽后无法继续。
2. **LLM 输出格式不稳定** —— 即使 Prompt 明确定义了格式，模型仍可能输出多余换行、漏掉字段、或在不该出 Final Answer 时提前输出 → 需要健壮的解析器 + 有限的格式修复能力。
3. **多轮上下文膨胀** —— 每轮追加 Thought/Action/Observation，8 轮后约 18 条消息，在 `exam-model-v3` 上下文窗口内完全够用，不裁剪。
4. **`ast` 安全计算边界** —— 需仔细处理除零、溢出、非法 AST 节点（如 `import` 语句、函数调用等），`ast.literal_eval` 只处理字面量但题目要求支持 `+` `-` `*` `/` `**` `()` 运算，需要自定义 `ast.NodeVisitor` 或 `ast.NodeTransformer`。
5. **工具调用参数解析** —— LLM 输出的 `Action Input` 可能是 JSON、纯文本、或奇怪的格式，解析时需要兼容多种情况。
6. **与 Task 1 的关系不明确** —— 考题未说明 Task 2 是否以 Task 1 输出为输入 [待确认]。若需关联，知识库可能需要包含 Task 1 的分类结果数据。
