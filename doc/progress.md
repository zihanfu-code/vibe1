# 整体进度

## 工程定性

本项目为"大模型 Python 编程能力笔试（模拟卷）"的编程实现，当前聚焦任务一：基于 LLM（OpenAI 兼容 API，模型 `exam-model-v3`）的客服工单智能分类器，技术栈为 Python 3.10+ + openai + httpx + pydantic，需求与验收标准来源于 `mock_exam.md`。

## 当前阶段

- [x] 阶段 0：启动检查
- [x] 阶段 1：问题定义
- [x] 阶段 2：方案选择（选定方案 A）
- [x] 阶段 3：系统骨架
- [x] 阶段 4：任务拆分（17 个子任务，4 个模块）
- [x] 阶段 5：全部代码实现完成

## 任务一交付物

| 文件 | 说明 |
|------|------|
| [workspace/task1/classifier.py](../workspace/task1/classifier.py) | 主程序（4 模块 14 函数 + main） |
| [workspace/task1/test_classifier.py](../workspace/task1/test_classifier.py) | 44 条 pytest 单测 |
| [workspace/task1/prompts/classify.txt](../workspace/task1/prompts/classify.txt) | Prompt 模板 |
| [data/tickets.json](../data/tickets.json) | 15 条测试工单 |

## 质量门禁

| 检查 | 结果 |
|------|------|
| pytest | 44 passed |
| mypy | no issues found |
| ruff | All checks passed |
