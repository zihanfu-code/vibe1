# 智能客服工单分类与 ReAct Agent 系统

> **项目类型**：AI 应用开发  
> **技术栈**：Python 3.10+ / OpenAI SDK / ReAct 架构  
> **交付物**：工单分类模块 + 迷你 ReAct Agent + 完整测试套件（153 条）  

---

## 项目概述

本项目是一个**智能客服工单处理系统**，由两个独立模块组成：

| 模块 | 定位 | 核心能力 |
|------|------|---------|
| **模块一**：智能分类器 | 客服工单自动分类与信息提取 | LLM 调用、Prompt Engineering、结构化响应解析、批量处理 |
| **模块二**：迷你 ReAct Agent | 多轮推理 + 工具调用的智能助手 | ReAct 循环、工具系统设计、ast 安全计算、CLI 交互 |

### 业务背景

企业客服系统每天接收大量用户工单，人工分类耗时且易出错。模块一通过 LLM 对工单自动分类并提取关键信息（订单号、情感倾向、紧急程度等），实现工单路由自动化。

与此同时，客服人员需要一个能**多步推理**的智能助手来回答复杂问题——例如"今天星期几？距离国庆还有多少天？用天数乘以产品 A 单价等于多少？"。这类问题需要 Agent 自主完成"思考→调用工具→观察结果→再思考"的循环，而非单轮问答。模块二从零实现了这一能力，不依赖任何 Agent 框架。

---

## 通用约定

| 约定 | 说明 |
|------|------|
| 代码目录 | 所有代码写入 `workspace/` 目录，按模块分目录：`workspace/task1/`、`workspace/task2/` |
| API 凭证 | 从环境变量读取：优先 `EXAM_API_KEY` / `EXAM_BASE_URL`，fallback `OPENAI_API_KEY` / `OPENAI_BASE_URL` |
| LLM 模型 | 统一使用 `exam-model-v3`，兼容 OpenAI Chat Completions 格式 |
| 依赖管理 | 预装依赖 `openai`、`httpx`、`pydantic`，不额外引入第三方包 |
| 交付要求 | 每个模块需提供可运行代码 + 单元测试 + 类型检查通过 |

---

# 模块一：智能分类器

## 业务场景

用户通过在线客服、邮件、App 等渠道提交工单，系统需要自动完成两项任务：

1. **业务分类**：将工单归入正确的业务线，路由给对应团队
2. **关键信息提取**：从工单文本中提取订单号、产品名、情感倾向、紧急度、摘要

## 功能需求

给定工单数据文件 `data/tickets.json`（15 条工单），每条格式如下：

```json
{
  "id": "TKT-001",
  "text": "我的订单 #8823 已经三天没发货了，什么时候能到？",
  "channel": "在线客服",
  "priority": null
}
```

编写 `classifier.py`，实现以下功能：

### 1. 数据加载与校验

- 从 `data/tickets.json` 读取工单列表
- 校验每条工单的必填字段（`id`、`text`）非空，`text` 长度 ≥ 10 个字符
- 不合规工单输出到 `output/invalid_tickets.json`，标注不合规原因
- 合规工单进入下一步处理

### 2. LLM 分类

对每条合规工单，调用 LLM 完成：

**(a) 业务分类** —— 归入以下类别之一：
- `订单与物流`
- `退换货与退款`
- `账户与登录`
- `产品咨询`
- `投诉与建议`

**(b) 关键信息提取** —— 以 JSON 格式返回：

```json
{
  "order_id": "订单号（如有，否则 null）",
  "product_name": "涉及产品名（如有，否则 null）",
  "sentiment": "positive / neutral / negative",
  "urgency": "low / medium / high",
  "summary": "15 字以内的工单摘要"
}
```

要求：
- Prompt 写入独立文件 `prompts/classify.txt`（模板化设计，`{ticket_text}` 占位符可复用）
- LLM 响应解析失败有重试机制（最多 2 次）
- 温度参数设为 0.1

### 3. 结果汇总

- 分类结果写入 `output/classified_tickets.json`
- 在 stdout 打印统计摘要：
  - 各类别数量（降序排列）
  - 紧急工单列表（urgency=high）
  - 情感分布（排除 error 工单，百分比保留 1 位小数）
  - 耗时 Top 3 工单
- 每条工单记录处理耗时（毫秒）

### 4. 异常处理

- 网络超时、API 状态错误、连接错误 → 统一转为 `RuntimeError` 向上传播
- LLM 返回空响应 → `RuntimeError`
- 文件不存在 / JSON 格式非法 → 打印错误信息并退出（exit code 1）
- 解析失败的工单不跳过，标记为 `error` 类别并写入输出文件

## 目录结构

```
workspace/task1/
├── classifier.py              # 主程序（4 模块 14 函数）
├── prompts/
│   └── classify.txt           # Prompt 模板
├── output/
│   ├── invalid_tickets.json   # 校验不通过的工单
│   └── classified_tickets.json
```

---

# 模块二：迷你 ReAct Agent

## 业务场景

客服人员需要一个智能助手来回答需要**多步推理 + 工具调用**的复杂问题。例如：

> "今天星期几？距离元旦还有多少天？用这两个天数之和乘以 3.14 等于多少？"

这类问题需要：
1. 先查询今天的日期（调用工具）
2. 计算距离元旦的天数（调用工具）
3. 用前两步的结果做数学运算（调用工具）
4. 汇总输出最终答案

传统单轮 LLM 问答无法完成此类任务。ReAct（Reasoning + Acting）Agent 通过"思考→行动→观察→再思考"的循环自主完成整个推理链。

## 系统架构

```
用户问题 → Agent（思考 → 调用工具 → 观察结果 → 再思考 → ...） → 最终答案
```

**架构约束**：不接受引入 LangChain、AutoGPT 等第三方 Agent 框架，所有逻辑从零实现。

## 功能需求

### 1. 工具系统

实现 3 个独立工具函数，Agent 通过 LLM 决策来调用：

| 工具名 | 功能 | 输入 | 输出 |
|--------|------|------|------|
| `search` | 从内置知识库检索信息 | 关键词字符串 | 匹配条目列表（JSON） |
| `calculator` | 安全计算数学表达式 | 表达式字符串 | 计算结果 |
| `datetime_query` | 查询日期时间信息 | 查询类型 | 日期时间字符串 |

#### search

- 内置知识库（≥ 20 条记录），覆盖 4 个领域：公司产品、行业标准、客户案例、工单知识
- 知识库以 Python 字典硬编码在代码中，数据驱动扩展
- 对标题和内容做子串匹配（大小写不敏感）
- 返回最多 5 条匹配结果，每条包含 `title`、`content`、`domain`

#### calculator

- 支持 `+` `-` `*` `/` `**` `()` 运算
- **禁止使用 `eval()`**，必须用 `ast.parse` + 自定义 `_eval_ast()` 递归求值
- 白名单节点：`Expression`、`BinOp`、`UnaryOp`、`Constant`
- 拒绝节点：`Call`、`Import`、`Attribute`、`Name`（防御代码注入）
- 表达式非法 → 返回错误信息，不崩溃

#### datetime_query

- `today` → 今天日期（`YYYY-MM-DD`）
- `weekday` → 中文星期几
- `days_until:<YYYY-MM-DD>` → 距离目标日期的天数

### 2. ReAct 循环

标准四步骤：

```
Step 1: LLM 输出 Thought（思考）+ Action（要调用的工具及参数）
Step 2: 执行工具调用，得到 Observation（观察结果）
Step 3: 将 Observation 反馈给 LLM，继续循环
Step 4: LLM 认为可以回答时输出 Final Answer，循环终止
```

要求：
- System Prompt 写入独立文件 `prompts/react_system.txt`，含 `{tools_description}` 占位符 + 4 条 Few-shot 示例（每个工具一条 + 闲聊一条）
- 输出格式严格约定：`Thought:` / `Action:` / `Action Input:` / `Final Answer:`
- 最多迭代 8 轮，超轮强制终止输出 `[超时] 未能得出结论`
- 温度参数 0.3
- LLM 输出无法解析时重试 1 次（不消耗轮次计数，整次会话仅一次）
- 解析器两级 fallback：严格正则 → 宽松正则（`(?i)` 大小写不敏感 + `\s*:\s*` 空白容错）
- 记录每一轮的完整信息（thought、action、action_input、observation、final_answer）

### 3. 交互与日志

- 命令行交互方式运行：
  ```
  $ python react_agent.py
  ReAct Agent 已就绪，请输入你的问题（输入 quit 退出）：
  > 今天星期几？距离元旦还有多少天？用这两个天数之和乘以 3.14 等于多少？
  ```
- 每一轮实时打印 `Thought → Action → Observation → Final Answer`
- 每次问答的完整日志独立写入 `output/agent_log_<timestamp>.json`（微秒精度文件名防冲突）
- 支持 `quit` / `exit` 退出（大小写不敏感）
- 空输入（仅空白字符）重新提示，不退出

### 4. 鲁棒性要求

- 调用了不存在的工具 → 返回 "未知工具" 提示，不崩溃
- 工具内部异常 → 返回 "工具执行异常" + 错误信息
- LLM 格式错乱 → 宽松正则容错 → 重试一次 → 仍失败则返回 error，保留已收集的轮次
- LLM 调用失败（RuntimeError）中途发生 → 返回 error SessionLog，保留失败前的所有轮次
- 纯闲聊问题 → Agent 可跳过工具调用直接输出 Final Answer
- Ctrl+C → 优雅退出，打印告别信息

### 5. 代码设计原则

- 工具系统与 Agent 核心解耦：添加新工具只需在 `TOOL_REGISTRY` 字典中加一行
- 解析器独立于 Agent 循环：`parse_react_output()` 可独立测试
- SessionLogger 只负责写入：不参与打印（`print_round()` 独立）、不参与 API 配置（`get_api_config()` 独立）
- 关键模块有类型注解（3 个 TypedDict）

## 目录结构

```
workspace/task2/
├── react_agent.py              # 主程序（5 层 ~540 行）
├── prompts/
│   └── react_system.txt        # ReAct System Prompt（4 条 Few-shot）
├── output/
│   └── agent_log_<timestamp>.json
```

---

## 质量门禁

以下三项必须全部通过方视为可交付：

```bash
# 单元测试
python -m pytest workspace/task1/test_classifier.py workspace/task2/test_react_agent.py

# 类型检查
python -m mypy workspace/task1/classifier.py
python -m mypy --explicit-package-bases workspace/task2/react_agent.py

# 代码风格
python -m ruff check workspace/task1/classifier.py workspace/task2/react_agent.py
```

当前状态：**153 passed / mypy ×2 Success / ruff All checks passed**。

---

## 交付物清单

| 类别 | 文件 | 说明 |
|------|------|------|
| 模块一源码 | [workspace/task1/classifier.py](workspace/task1/classifier.py) | 378 行，4 模块 14 函数 |
| 模块一测试 | [workspace/task1/test_classifier.py](workspace/task1/test_classifier.py) | 42 条 |
| 模块一 Prompt | [workspace/task1/prompts/classify.txt](workspace/task1/prompts/classify.txt) | 分类 Prompt 模板 |
| 模块二源码 | [workspace/task2/react_agent.py](workspace/task2/react_agent.py) | 535 行，5 层架构 |
| 模块二测试 | [workspace/task2/test_react_agent.py](workspace/task2/test_react_agent.py) | 111 条 |
| 模块二 Prompt | [workspace/task2/prompts/react_system.txt](workspace/task2/prompts/react_system.txt) | ReAct System Prompt |
| 设计文档 | [doc/DELIVERY.md](doc/DELIVERY.md) | 交付说明（README + 设计 + 测试 + 风险 + 演示） |
| 自检报告 | [doc/self-check.md](doc/self-check.md) | QA 系统性自检 |
| 安全审查 ×2 | [doc/security-review-task1.md](doc/security-review-task1.md) / [task2](doc/security-review-task2.md) | 共 24 个问题已分级 |
| 交接文档 | [doc/handoff.md](doc/handoff.md) | 决策记录 + 踩坑清单 |

---

> 完整交付说明、设计决策、测试覆盖矩阵、风险与限制、演示流程详见 [doc/DELIVERY.md](doc/DELIVERY.md)。
