# 智能客服工单分类与 ReAct Agent 系统

基于 LLM 的智能客服工单处理系统，包含两个独立模块：**工单自动分类器**与**迷你 ReAct Agent**。

---

## 项目结构

```
vibe1/
├── data/
│   └── tickets.json                 # 工单测试数据（15 条）
├── workspace/
│   ├── task1/
│   │   ├── classifier.py            # 模块一：工单分类器（378 行）
│   │   ├── test_classifier.py       # 单元测试（42 条）
│   │   ├── prompts/
│   │   │   └── classify.txt         # 分类 Prompt 模板
│   │   └── output/                  # 分类结果输出
│   └── task2/
│       ├── react_agent.py           # 模块二：ReAct Agent（535 行）
│       ├── test_react_agent.py      # 单元测试（111 条）
│       ├── prompts/
│       │   └── react_system.txt     # ReAct System Prompt（4 条 Few-shot）
│       └── output/                  # Agent 对话日志输出
├── doc/
│   ├── DELIVERY.md                  # 交付说明（架构、设计决策、测试覆盖）
│   ├── self-check.md                # QA 系统性自检报告
│   ├── security-review-task1.md     # 模块一安全审查
│   ├── security-review-task2.md     # 模块二安全审查
│   └── handoff.md                   # 交接文档（决策记录 + 踩坑清单）
└── VIBE_CODING_TEMPLATE.md          # Vibe Coding 开发流程模板
```

---

## 模块一：智能分类器（`workspace/task1/`）

对客服工单自动完成**业务分类**与**关键信息提取**：

| 能力 | 说明 |
|------|------|
| 业务分类 | 5 个类别：订单与物流、退换货与退款、账户与登录、产品咨询、投诉与建议 |
| 信息提取 | 订单号、产品名、情感倾向（positive/neutral/negative）、紧急度（low/medium/high）、15 字摘要 |
| 数据校验 | 必填字段检查，不合规工单分流至 `invalid_tickets.json` |
| 统计报告 | 类别分布、紧急工单列表、情感占比、耗时 Top 3 |

```
load_tickets → split_tickets → classify_ticket × N → write_output + print_summary
                     └── invalid → write_invalid_output
```

---

## 模块二：迷你 ReAct Agent（`workspace/task2/`）

不依赖任何第三方 Agent 框架，从零实现的 ReAct 推理循环 + 工具调用：

```
用户问题 → Agent → Thought → Action → 工具执行 → Observation → Thought → ... → Final Answer
```

### 内置工具

| 工具 | 功能 | 实现细节 |
|------|------|---------|
| `search` | 知识库检索 | 24 条内置记录，4 个领域，大小写不敏感子串匹配 |
| `calculator` | 安全表达式计算 | `ast.parse` + 白名单递归求值，禁止 `eval()`，防御代码注入 |
| `datetime_query` | 日期时间查询 | `today` / `weekday` / `days_until:<date>` |

### 核心特性

- 两级解析器 fallback（严格正则 → 宽松正则容错）
- 解析失败重试（不消耗推理轮次）
- 最多 8 轮推理，超时强制终止
- 每轮实时打印 `Thought → Action → Observation`
- 日志按微秒精度写入 `output/agent_log_<timestamp>.json`
- `quit`/`exit`/`Ctrl+C` 优雅退出

---

## 快速开始

### 环境要求

- Python 3.10+
- 依赖：`openai`、`httpx`、`pydantic`

```bash
python -m pip install openai pytest mypy ruff
```

### API 凭证

```bash
export EXAM_API_KEY="your-api-key"
export EXAM_BASE_URL="https://your-api.com/v1"
```

优先级：`EXAM_API_KEY` > `OPENAI_API_KEY`，`EXAM_BASE_URL` > `OPENAI_BASE_URL`

### 运行

```bash
# 模块一：工单分类（串行，约 45 秒）
python workspace/task1/classifier.py

# 模块二：ReAct Agent 交互式问答
python workspace/task2/react_agent.py
```

---

## 质量门禁

```bash
# 全量单元测试（153 条）
python -m pytest workspace/task1/test_classifier.py workspace/task2/test_react_agent.py -v

# 类型检查
python -m mypy workspace/task1/classifier.py
python -m mypy --explicit-package-bases workspace/task2/react_agent.py

# 代码风格
python -m ruff check workspace/task1/classifier.py workspace/task2/react_agent.py
```

状态：**153 passed / mypy ×2 Success / ruff All checks passed**

---

## 技术决策

| 决策 | 理由 |
|------|------|
| 单文件部署 | 满足考题目录结构要求 |
| AST 安全计算 | 白名单节点，拒绝 `Call`/`Import`/`Attribute`/`Name` |
| 朴素串行处理 | 15 条工单约 45 秒，可接受 |
| 知识库硬编码 | 考题场景固定，数据驱动扩展只需改列表 |
| 两级解析 fallback | 严格正则先匹配，宽松正则（`(?i)` + 空白容错）兜底 |
| 不裁剪上下文 | 8 轮 ReAct 约 18 条消息，模型窗口够用 |

---

## 技术栈

Python 3.10+ / OpenAI SDK / ReAct 架构 / `ast` 安全求值 / Pydantic 类型校验 / pytests / mypy / ruff

---

## 更多文档

| 文档 | 内容 |
|------|------|
| [doc/DELIVERY.md](doc/DELIVERY.md) | 完整交付说明（架构设计、测试矩阵、风险与限制、演示流程） |
| [doc/self-check.md](doc/self-check.md) | QA 自检报告（测试缺口分级、已知 flaky） |
| [doc/security-review-task1.md](doc/security-review-task1.md) | 模块一安全审查 |
| [doc/security-review-task2.md](doc/security-review-task2.md) | 模块二安全审查 |
| [doc/handoff.md](doc/handoff.md) | 交接文档（决策记录 + 踩坑清单） |
