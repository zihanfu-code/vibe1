# LLM 模块

## 依赖

无（可与校验模块并行开发）

## 子任务

### 2.1 实现 `get_api_config()`

- [x] 从环境变量读取 API Key：优先 `EXAM_API_KEY`，fallback `OPENAI_API_KEY`
- [x] 从环境变量读取 Base URL：优先 `EXAM_BASE_URL`，fallback `OPENAI_BASE_URL`
- [x] 任一项缺失时给出明确报错并退出
- [x] 返回 `tuple[str, str]`：`(api_key, base_url)`

**验收**：正确读取环境变量，缺失时正确报错 ✅

### 2.2 实现 `load_prompt_template()`

- [x] 从 `prompts/classify.txt` 读取模板文本
- [x] 文件不存在时报错退出
- [x] 返回 `str`

**验收**：模板包含 `{ticket_text}` 占位符 ✅

### 2.3 实现 `build_prompt()`

- [x] 将模板中的 `{ticket_text}` 替换为实际工单文本
- [x] 返回替换后的完整 Prompt

**验收**：2 条测试（单替换、多替换）全部通过 ✅

### 2.4 实现 `create_client()`

- [x] 用 `openai.OpenAI` 创建客户端，传入 `base_url` 和 `api_key`
- [x] 设置超时时间为 30 秒

**验收**：返回 `openai.OpenAI` 实例 ✅

### 2.5 实现 `call_llm()`

- [x] 调用 `client.chat.completions.create()`，模型 `exam-model-v3`，温度 0.1
- [x] 传入 system prompt 设定角色，user message 为 Prompt 内容
- [x] 捕获网络超时（`APITimeoutError`）、API 错误（`APIStatusError`）等异常
- [x] 成功时返回 `response.choices[0].message.content`
- [x] 失败时抛出 `RuntimeError`（供上层重试）

**验收**：mock 测试覆盖 happy path + 超时 + API 错误 ✅

### 2.6 实现 `parse_llm_response()`

- [x] 从 LLM 原始响应文本中提取 JSON（处理 markdown 代码块包裹 + 前后文字）
- [x] 用 `json.loads` 解析
- [x] 校验必填字段：`category`、`sentiment`、`urgency`、`summary`
- [x] 可选字段 `order_id`、`product_name` 缺失时补 `None`
- [x] 校验 `category` 在 5 个合法类别内
- [x] 校验 `sentiment` 在 `positive/neutral/negative` 内
- [x] 校验 `urgency` 在 `low/medium/high` 内
- [x] 解析失败抛出 `ValueError`（供上层重试）
- [x] 成功返回 `ExtractionResult`

**验收**：10 条测试全部通过 ✅
