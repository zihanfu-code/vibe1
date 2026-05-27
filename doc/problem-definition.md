# 问题定义 —— 任务一：智能分类器

## 1. 最终交付物

- 一个可运行的 Python 脚本 `workspace/task1/classifier.py`
- 执行后：
  - 从 `data/tickets.json` 读取工单，校验并分离出合规/不合规工单
  - 对合规工单调用 LLM 完成分类 + 关键信息提取
  - 将不合规工单写入 `output/invalid_tickets.json`
  - 将分类结果写入 `output/classified_tickets.json`
  - stdout 打印统计摘要（各类别数量、高紧急工单列表、平均情感分布、处理耗时 Top 3）
- 配套文件：
  - `prompts/classify.txt`：可复用的 Prompt 模板
  - 运行截图（验证用）

## 2. 硬约束

- Python 3.10+，只允许使用标准库 + `openai` + `httpx` + `pydantic`
- LLM API 端点从环境变量 `EXAM_API_KEY` 和 `EXAM_BASE_URL` 读取
- API 兼容 OpenAI Chat Completions 格式，模型名 `exam-model-v3`
- 不得 `pip install` 额外包
- Prompt 必须存为独立模板文件，不可硬编码在代码中
- LLM 温度参数 0.1
- JSON 解析失败最多重试 2 次
- 目录结构必须符合考题规定

## 3. 隐含要求

- 校验规则要明确给出不合规原因（不是简单的"校验失败"）
- LLM 返回的 JSON 可能存在格式问题（前后多余文字、缺失字段等），需要健壮解析
- 处理耗时统计应该是端到端的（含网络调用时间）
- 15 条工单应覆盖 5 个分类类别，且应包含少量无效数据以验证校验逻辑（已确认：自己构造测试数据，`data/tickets.json` 已就位）

## 4. 什么叫完成（验收条件）

- [ ] `python classifier.py` 正常运行到结束，无未处理异常
- [ ] `output/invalid_tickets.json` 包含不合规工单及其原因
- [ ] `output/classified_tickets.json` 包含每条合规工单的分类结果和提取的结构化字段
- [ ] stdout 输出的统计摘要数据与文件内容一致
- [ ] 每条工单有处理耗时记录（毫秒），耗时最长的 3 条被标注
- [ ] 网络超时 / API 异常时有错误处理，不会崩溃
- [ ] `prompts/classify.txt` 是模板化设计（可替换工单文本复用）
- [ ] 代码有关键类型注解

## 5. 最容易翻车的风险点

1. **LLM 输出格式不稳定**：即使 Prompt 约束了 JSON 格式，模型仍可能输出多余文字或格式错乱 → 需要健壮的 JSON 提取 + 重试机制
2. **API 不可用**：考试 API 端点可能网络不通或 Key 无效 → 本地开发阶段需要 mock 或可替代的测试端点
3. **数据文件未知**：已确认自己构造，字段与题目描述一致，风险已消除。
4. **Prompt 设计不当**：分类准确率和 JSON 格式遵从度高度依赖 Prompt 质量，可能需要多轮调试
5. **时间控制**：15 条工单串行调用 LLM，加上重试，可能在考试时限内耗时过长
