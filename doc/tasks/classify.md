# 分类模块（编排层）

## 依赖

- 校验模块（需 `RawTicket` 类型）
- LLM 模块（需 `load_prompt_template`、`build_prompt`、`call_llm`、`parse_llm_response`、`create_client`）

## 子任务

### 3.1 定义数据类型

- [x] 定义 `ExtractionResult`、`ClassifiedTicket` 两个 TypedDict
- [x] `ClassifiedTicket` 继承 `RawTicket` + `ExtractionResult` 全部字段 + `processing_time_ms: float` + `error_reason: str | None`

**验收**：`python -c "from classifier import ExtractionResult, ClassifiedTicket; print('OK')"` 无报错 ✅

### 3.2 实现 `classify_ticket()`

- [x] 接收参数：`ticket: RawTicket`、`template: str`、`client: openai.OpenAI`、`max_retries: int = 2`
- [x] `time.perf_counter()` 开始计时
- [x] 调用 `build_prompt(template, ticket["text"])` 组装 Prompt
- [x] 调用 `call_llm(client, prompt)`
- [x] 调用 `parse_llm_response(raw)` 解析
- [x] 若 `call_llm` 或 `parse_llm_response` 失败 → 重试（最多 `max_retries` 次）
- [x] 重试耗尽仍失败 → 返回 `ClassifiedTicket`，所有分类字段填 `"error"`，`error_reason` 填错误描述
- [x] 成功 → 组装 `ClassifiedTicket`，`error_reason` 为 `None`
- [x] `time.perf_counter()` 结束计时，计算 `processing_time_ms`
- [x] 返回 `ClassifiedTicket`

**验收**：happy path + 重试成功 + 重试耗尽 + 计时 共 4 条测试通过 ✅

### 3.3 实现 `classify_all()`

- [x] 接收 `valid_tickets: list[RawTicket]`
- [x] 内部创建 client、加载模板
- [x] 逐条调用 `classify_ticket()`
- [x] 收集所有 `ClassifiedTicket` 到列表
- [x] 返回 `list[ClassifiedTicket]`

**验收**：批量处理 + 空列表 共 2 条测试通过 ✅
