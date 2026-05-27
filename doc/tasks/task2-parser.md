# 解析模块（L3）

## 依赖

- L1 数据结构（需 `RoundRecord` 相关字段类型）

## 子任务

### 3.1 实现严格正则匹配

- [ ] 签名：`parse_react_output(raw: str) -> dict | None`
- [ ] 用正则提取 `Thought:` 内容（必填）
- [ ] 用正则判断是 `Final Answer:` 还是 `Action:` + `Action Input:`
- [ ] `Final Answer` 路径：返回 `{"thought": ..., "action": None, "action_input": None, "final_answer": ...}`
- [ ] `Action` 路径：返回 `{"thought": ..., "action": ..., "action_input": ..., "final_answer": None}`
- [ ] 关键字段缺失时返回 `None`

**验收**：pytest 覆盖——标准 Action 格式、标准 Final Answer 格式、字段缺失返回 None

### 3.2 实现宽松匹配 fallback

- [ ] 大小写不敏感匹配（`thought:` / `Thought:` / `THOUGHT:`）
- [ ] 允许多余空白和换行
- [ ] 允许 Final Answer 在 Action 之前（以 Final Answer 为准）
- [ ] 宽松匹配仍失败 → 返回 `None`

**验收**：pytest 覆盖——小写标签、多余空行、标签间有换行

### 3.3 处理边界情况

- [ ] 空字符串输入 → 返回 `None`
- [ ] 只有 Thought 没有 Action 或 Final Answer → 返回 `None`
- [ ] 同时有 Action 和 Final Answer → Final Answer 优先
- [ ] LLM 返回纯文本闲聊（无格式标签）→ 视为直接 Final Answer

**验收**：pytest 覆盖——空输入、仅 Thought、闲聊文本
