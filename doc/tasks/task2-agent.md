# Agent 模块（L4）

## 依赖

- L1 数据结构（全部 TypedDict）
- L2 工具层（TOOL_REGISTRY）
- L3 解析层（parse_react_output）
- 外部文件：`prompts/react_system.txt`（需先创建）

## 子任务

### 4.0 创建 `prompts/react_system.txt`

- [ ] 角色设定：ReAct Agent，通过思考-行动-观察循环回答问题
- [ ] 包含 `{tools_description}` 占位符（运行时注入工具列表）
- [ ] 定义输出格式（`Thought:` / `Action:` / `Action Input:` / `Final Answer:`）
- [ ] 规则：每轮只有一个 Action 或 Final Answer、信息够了直接回答、闲聊不需要工具
- [ ] 给出 1-2 个示例（Few-shot）

**验收**：文件存在，包含 `{tools_description}` 占位符和输出格式定义

### 4.1 实现 `ReActAgent.__init__()`

- [ ] 参数：`api_key`、`base_url`、`model`（默认 `exam-model-v3`）、`temperature`（默认 0.3）、`max_rounds`（默认 8）、`max_retries`（默认 1）、`tools`（默认 TOOL_REGISTRY）
- [ ] 创建 `openai.OpenAI` 客户端，设置 30 秒超时
- [ ] 加载 `prompts/react_system.txt`，用工具描述替换 `{tools_description}` 占位符
- [ ] 存储所有配置参数

**验收**：创建实例不报错，`client` 和 `system_prompt` 属性可访问

### 4.2 实现 `_build_tools_description()`

- [ ] 从 TOOL_REGISTRY 生成工具描述文本
- [ ] 格式：工具名 + 描述 + 参数说明 + 示例

**验收**：生成的文本包含 3 个工具名称及其描述

### 4.3 实现 `_call_llm()`

- [ ] 签名：`_call_llm(messages: list[dict]) -> str`
- [ ] 调用 `client.chat.completions.create()`，模型 `exam-model-v3`，温度 0.3
- [ ] 捕获 `APITimeoutError` → 抛出 `RuntimeError("LLM 调用超时")`
- [ ] 捕获 `APIStatusError` → 抛出 `RuntimeError("LLM API 错误: ...")`
- [ ] 成功返回 `response.choices[0].message.content`

**验收**：mock 测试覆盖 happy path + 超时 + API 错误

### 4.4 实现 `_execute_tool()`

- [ ] 签名：`_execute_tool(name: str, input_str: str) -> str`
- [ ] 查 TOOL_REGISTRY，工具不存在 → 返回 `"错误：未知工具 '{name}'"`
- [ ] 调用工具函数，捕获异常 → 返回 `"错误：工具执行异常 - ..."`
- [ ] 正常返回工具执行结果（转为字符串）

**验收**：pytest 覆盖——正常执行、未知工具、工具抛异常

### 4.5 实现 `run()` —— ReAct 主循环

- [ ] 签名：`run(question: str) -> SessionLog`
- [ ] 初始化 `messages = [system, user(question)]`
- [ ] 初始化 `rounds: list[RoundRecord] = []`
- [ ] for round in 1..max_rounds:
  - [ ] 调用 `_call_llm(messages)`，获取原始响应
  - [ ] 调用 `parse_react_output(raw)`，失败 → 重试（最多 max_retries 次）
  - [ ] 重试耗尽 → `status="error"`，终止
  - [ ] 解析出 `final_answer` → 记录最后一轮，`status="success"`，终止
  - [ ] 解析出 `action` → 调用 `_execute_tool()`，结果作为 `Observation` 追加到 messages
  - [ ] 组装 `RoundRecord`，追加到 rounds 列表
- [ ] 超轮 → `status="timeout"`，`final_answer` = `"[超时] 未能得出结论"`
- [ ] 返回 `SessionLog`

**验收**：mock 测试覆盖——最终答案、工具调用循环、超时、解析重试耗尽

### 4.6 实现 `_retry_on_parse_failure()`

- [ ] 解析失败时追加一条 user 消息提醒 LLM 遵循格式
- [ ] 只重试 1 次（`max_retries`），仍失败则终止
- [ ] 将重试信息反映在 RoundRecord 中

**验收**：mock 测试——首次格式错误 → 提醒 → 第二次正确 → 继续
