# 报告模块

## 依赖

- 校验模块（需 `InvalidTicket` 类型）
- 分类模块（需 `ClassifiedTicket` 类型）

## 子任务

### 4.1 实现 `write_invalid_output()`

- [x] 将 `list[InvalidTicket]` 写入 `output/invalid_tickets.json`
- [x] JSON 格式化输出（`indent=2, ensure_ascii=False`）
- [x] 写入失败时打印错误但不崩溃

**验收**：文件写入 + 空列表 共 2 条测试通过 ✅

### 4.2 实现 `write_classified_output()`

- [x] 将 `list[ClassifiedTicket]` 写入 `output/classified_tickets.json`
- [x] JSON 格式化输出（`indent=2, ensure_ascii=False`）
- [x] 写入失败时打印错误但不崩溃

**验收**：文件写入 + 空列表 共 2 条测试通过 ✅

### 4.3 实现 `print_summary()`

- [x] **类别分布**：统计每个 `category` 的工单数量（含 `error` 类别），降序排列打印
- [x] **紧急工单列表**：筛选 `urgency == "high"` 的工单，打印 `id` + `summary`
- [x] **情感分布**：统计 `sentiment`（positive / neutral / negative）各占比（百分比，保留 1 位小数），排除 `error` 的工单
- [x] **耗时 Top 3**：按 `processing_time_ms` 降序排列，打印前 3 条的 `id` + 耗时（毫秒）
- [x] 输出格式清晰，用分隔线划分四个区块

**验收**：6 条测试（四区块齐全、降序排列、紧急列表、无紧急显示空、排除 error、Top 3）全部通过 ✅

### 4.4 实现 `main()` 串联

- [x] 调用 `load_tickets()` → `split_tickets()` → `write_invalid_output()`
- [x] 调用 `classify_all()` → `write_classified_output()`
- [x] 调用 `print_summary()`
- [x] `if __name__ == "__main__": main()`

**验收**：`python workspace/task1/classifier.py` 跑通全流程，生成两个输出文件 + stdout 打印摘要 ✅
