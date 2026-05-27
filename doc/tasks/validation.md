# 校验模块

## 依赖

无（可率先开始，与 LLM 模块并行）

## 子任务

### 1.1 定义数据类型

- [x] 定义 `RawTicket`、`InvalidTicket` 两个 TypedDict
- [x] `InvalidTicket` 继承 `RawTicket`，增加 `reason: str` 字段

**验收**：`python -c "from classifier import RawTicket, InvalidTicket; print('OK')"` 无报错 ✅

### 1.2 实现 `load_tickets()`

- [x] 从 `data/tickets.json` 读取 JSON 文件
- [x] 文件不存在或 JSON 格式错误时给出明确报错并退出
- [x] 返回 `list[RawTicket]`

**验收**：`python -c "from classifier import load_tickets; print(len(load_tickets('data/tickets.json')))"` 输出 `15` ✅

### 1.3 实现 `validate_ticket()`

- [x] 检查 `id` 字段：非空字符串（`None`、`""` 均不合格）
- [x] 检查 `text` 字段：非空字符串 且 长度 ≥ 4
- [x] 返回 `str | None`：合规返回 `None`，不合规返回具体原因

**验收**：8 条边界测试全部通过 ✅

### 1.4 实现 `split_tickets()`

- [x] 对列表逐条调用 `validate_ticket()`
- [x] 合规的进入 `valid` 列表，不合规的构造 `InvalidTicket`（附加 `reason`）进入 `invalid` 列表
- [x] 返回 `tuple[list[RawTicket], list[InvalidTicket]]`

**验收**：15 条工单正确拆分为 12 valid + 3 invalid ✅
