# 工具模块（L2）

## 依赖

- L1 数据结构（需 `ToolEntry` 类型）

## 子任务

### 2.1 构建知识库

- [ ] 硬编码 `KNOWLEDGE_BASE: list[dict]`，≥20 条记录
- [ ] 覆盖 3 个领域：公司产品信息、行业标准数据、客户案例
- [ ] 另加少量 Task 1 的工单摘要条目
- [ ] 每条记录含 `title`、`content`、`domain` 字段

**验收**：`python -c "from react_agent import KNOWLEDGE_BASE; assert len(KNOWLEDGE_BASE) >= 20"` 通过

### 2.2 实现 `search()` 函数

- [ ] 签名：`search(keyword: str) -> list[dict]`
- [ ] 对 `title` + `content` 做不区分大小写的子串匹配
- [ ] 返回最多 5 条匹配结果，每条含 `title` 和 `content`
- [ ] 无匹配时返回空列表

**验收**：pytest 覆盖——完全匹配、部分匹配、大小写不敏感、无匹配、最多 5 条

### 2.3 实现 `calculator()` 函数（ast 安全解析）

- [ ] 签名：`calculator(expression: str) -> str`
- [ ] 使用 `ast.parse(expression, mode='eval')` 解析
- [ ] 实现 `_eval_ast(node)` 递归求值，白名单运算符：`+` `-` `*` `/` `**`、数字、`BinOp`、`UnaryOp`
- [ ] 拒绝 `Call`、`Import`、`Attribute`、`Name` 等非法节点
- [ ] 处理除零错误 → 返回 `"错误：除零"`
- [ ] 处理非法表达式 → 返回 `"错误：表达式非法"`
- [ ] 返回计算结果字符串

**验收**：pytest 覆盖——加减乘除、幂运算、括号优先级、除零、非法字符、import 攻击、浮点数

### 2.4 实现 `datetime_query()` 函数

- [ ] 签名：`datetime_query(query_type: str) -> str`
- [ ] 支持 `today` → 返回 `YYYY-MM-DD`
- [ ] 支持 `weekday` → 返回星期几（中文）
- [ ] 支持 `days_until:<YYYY-MM-DD>` → 返回距离该日期的天数
- [ ] 不支持的查询类型返回错误提示

**验收**：pytest 覆盖——today、weekday、days_until（正数/负数/今天）、非法格式

### 2.5 定义 `TOOL_REGISTRY` 注册表

- [ ] `dict[str, ToolEntry]`，包含 3 个工具的注册条目
- [ ] 每个条目含 `fn`、`description`、`param_desc`
- [ ] 加新工具只需在注册表中加一行

**验收**：`python -c "from react_agent import TOOL_REGISTRY; assert len(TOOL_REGISTRY) == 3"` 通过
