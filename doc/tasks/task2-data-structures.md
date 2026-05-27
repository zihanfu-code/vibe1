# 数据结构模块（L1）

## 依赖

无（最先执行）

## 子任务

### 1.1 定义 `ToolEntry` TypedDict

- [ ] 字段：`fn: Callable`、`description: str`、`param_desc: str`
- [ ] 用于工具注册表的值类型

**验收**：`python -c "from react_agent import ToolEntry; print('OK')"` 无报错

### 1.2 定义 `RoundRecord` TypedDict

- [ ] 字段：`round: int`、`thought: str`、`action: str | None`、`action_input: str | None`、`observation: str | None`、`final_answer: str | None`

**验收**：`python -c "from react_agent import RoundRecord; print('OK')"` 无报错

### 1.3 定义 `SessionLog` TypedDict

- [ ] 字段：`question: str`、`rounds: list[RoundRecord]`、`final_answer: str | None`、`total_rounds: int`、`status: str`

**验收**：`python -c "from react_agent import SessionLog; print('OK')"` 无报错
