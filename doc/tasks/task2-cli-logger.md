# CLI + 日志模块（L5）

## 依赖

- L4 Agent 层（ReActAgent 类）
- 环境变量配置（复用 Task 1 的 get_api_config 逻辑）

## 子任务

### 5.1 实现 `get_api_config()`

- [ ] 签名：`get_api_config() -> tuple[str, str]`
- [ ] 优先 `EXAM_API_KEY`，fallback `OPENAI_API_KEY`
- [ ] 优先 `EXAM_BASE_URL`，fallback `OPENAI_BASE_URL`
- [ ] 任一缺失 → `sys.exit(1)` 并打印明确错误信息
- [ ] 与 Task 1 逻辑完全一致

**验收**：set env → 调用 → 正确返回；unset env → 调用 → 退出并打印错误

### 5.2 实现 `SessionLogger` 类

- [ ] 属性：`question`、`rounds: list[RoundRecord]`、`final_answer`、`status`、`start_time`
- [ ] 方法 `add_round(record: RoundRecord)` → 追加轮次
- [ ] 方法 `set_final(answer: str | None, status: str)` → 设置最终结果
- [ ] 方法 `to_json(filepath: str)` → 写入完整 JSON 日志（`indent=2, ensure_ascii=False`）
- [ ] 写入失败时打印错误但不崩溃

**验收**：pytest 覆盖——add_round、set_final、to_json 写入内容校验

### 5.3 实现 `print_round()` 格式化输出

- [ ] 逐轮打印 Thought（截断显示，≤80 字符）
- [ ] 打印 Action → Action Input
- [ ] 打印 Observation（截断显示，≤120 字符）
- [ ] 打印分隔线区分各轮
- [ ] 最后一轮打印 Final Answer（加醒目分隔线）

**验收**：手动运行验证输出可读性

### 5.4 实现 `main()` CLI 交互循环

- [ ] 调用 `get_api_config()` 获取配置
- [ ] 创建 `ReActAgent` 实例
- [ ] 打印就绪提示（含可用工具列表）
- [ ] `while True:` 循环：
  - [ ] `input("> ")` 读取用户输入
  - [ ] 空输入 → 跳过
  - [ ] `quit` / `exit` → 打印 goodbye 并 `break`
  - [ ] 调用 `agent.run(question)`
  - [ ] 逐轮调用 `print_round()` 打印过程
  - [ ] 打印 Final Answer
  - [ ] 调用 `logger.to_json(f"output/agent_log_{timestamp}.json")` 写入日志
  - [ ] 打印日志文件路径

**验收**：`python react_agent.py` 启动 → 输入问题 → 看到完整 ReAct 过程 → 输出文件存在

### 5.5 `if __name__ == "__main__": main()`

- [ ] 入口保护

**验收**：直接运行可启动，import 不触发 main
