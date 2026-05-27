# Task 1 安全审查 & 质量报告

> 审查文件：[workspace/task1/classifier.py](../workspace/task1/classifier.py) + [test_classifier.py](../workspace/task1/test_classifier.py)
> 审查日期：2026-05-27

---

## 一、发现的问题清单

### P0 — 必须修复（规格不符 / 生产崩溃）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 1 | **规格不符** | `classifier.py:68` | `validate_ticket()` 文本最小长度用 **4** 字符，考题明确要求 **≥10** 字符（mock_exam.md 第 67 行）。当前 "申请退款"（4 字）通过校验，按规格应拒绝。 |
| 2 | **未处理异常** | `classifier.py:345-370` | `main()` 无顶层 `try/except`。若 `data/tickets.json` 不存在或 JSON 格式非法，用户看到的是 raw traceback（`FileNotFoundError` / `JSONDecodeError`），而非可读的错误信息。 |

### P1 — 应该修复（鲁棒性 / 数据契约）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 3 | **异常范围过宽** | `classifier.py:233` | `classify_ticket()` 用裸 `except Exception` 捕获所有异常后重试，包括永远不会自愈的 `TypeError`、`AttributeError` 等代码逻辑错误。应只重试可恢复异常（网络超时、API 错误、解析失败），编程错误应直接暴露。 |
| 4 | **无效枚举值** | `classifier.py:244-249` | 重试耗尽后，error 工单的 `sentiment`/`urgency` 被设为字符串 `"error"`，不在合法集合 `{"positive","neutral","negative"}` / `{"low","medium","high"}` 内。下游消费者如按合法枚举值消费会出错。 |
| 5 | **LLM 调用异常未区分** | `classifier.py:135-155` | `call_llm()` 只 catch 了 `APITimeoutError`、`APIStatusError`、`APIConnectionError`，但 `openai` 库还可能抛出 `APIResponseValidationError`、`AuthenticationError` 等。未预见的 OpenAI 异常会穿透为裸 `Exception`，被 retry 循环吞掉。 |

### P2 — 已知限制（可接受，记录即可）

| # | 类别 | 位置 | 问题 |
|---|------|------|------|
| 6 | **输出字段未校验长度** | `classifier.py:158-196` | `summary` 字段考题要求"15 字以内"，代码未截断或校验，依赖 LLM 自觉遵守。实际运行中可能产生超长摘要。 |
| 7 | **order_id 格式未清洗** | `classifier.py:158-196` | Prompt 要求提取纯数字，但代码不做后处理。LLM 可能返回 `"#8823"` 带 `#` 前缀。 |
| 8 | **硬编码输出路径** | `classifier.py:278-293` | 输出路径硬编码为 `output/` 相对路径，依赖 CWD。从项目根目录外运行会写到意外位置。 |
| 9 | **无 API URL 格式校验** | `classifier.py:105-116` | `EXAM_BASE_URL` 若设为非法 URL（如 `not-a-url`），OpenAI 客户端在首次调用时才报错，错误信息可能不直观。 |
| 10 | **串行处理无进度恢复** | `classifier.py:259-271` | 15 条工单串行处理，若第 14 条时进程被杀，前 13 条结果全部丢失。考试时限内可接受（handoff 决策 #1），但生产环境需要断点续跑。 |

---

## 二、按优先级排序

```
P0 (2 项)  >  P1 (3 项)  >  P2 (5 项)
```

P0 直接影响考试评分（规格不符）和基本用户体验（traceback）。
P1 在边界条件下行为变差，但不影响正常路径。
P2 是务实取舍，不需要立即改动。

---

## 三、最小必要修改建议

### Fix 1：文本最小长度改为 10（P0 #1）

**文件**：[classifier.py:68](../workspace/task1/classifier.py#L68)

```python
# 当前
if len(text.strip()) < 4:
    return f"工单文本过短（{len(text.strip())} 字，需 ≥ 4）"

# 修改为
if len(text.strip()) < 10:
    return f"工单文本过短（{len(text.strip())} 字，需 ≥ 10）"
```

**同步修改测试**：[test_classifier.py](../workspace/task1/test_classifier.py)
- `test_text_too_short`：`"退款"`（2 字）改为 `"退款申请"`（4 字）仍断言 reject（因为 < 10）。
- `test_text_exactly_4_chars`：删除或改为 `test_text_exactly_10_chars`（10 字文本验证通过）。
- `test_split_tests`：第 131 行 `"退款"` 改为 `< 10 字的文本`。

### Fix 2：main() 加顶层异常捕获（P0 #2）

**文件**：[classifier.py:345](../workspace/task1/classifier.py#L345)

在 `main()` 函数体最外层包一层 `try/except`：

```python
def main() -> None:
    try:
        tickets = load_tickets("data/tickets.json")
        # ... 现有逻辑 ...
    except FileNotFoundError:
        print("错误：找不到 data/tickets.json，请确认文件路径", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"错误：tickets.json 格式非法 - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"错误：程序异常 - {e}", file=sys.stderr)
        sys.exit(1)
```

### Fix 3：classify_ticket 收窄异常捕获（P1 #3）

**文件**：[classifier.py:233](../workspace/task1/classifier.py#L233)

```python
# 当前
except Exception as e:

# 修改为：只重试可恢复异常
except (RuntimeError, ValueError) as e:
```

`RuntimeError` 来自 `call_llm()`（超时/API 错误/连接错误），`ValueError` 来自 `parse_llm_response()`（JSON 解析/校验失败）。编程错误（`TypeError`、`AttributeError` 等）不应被捕获和重试。

### Fix 4：error 工单用合法枚举值（P1 #4）

**文件**：[classifier.py:244-249](../workspace/task1/classifier.py#L244-L249)

```python
# 当前
category="error",
sentiment="error",
urgency="error",
summary="error",

# 修改为：使用合法值 + error_reason 字段区分
category="error",
sentiment="neutral",   # 或保留 "error" 但在 VALID_SENTIMENTS 中追加
urgency="low",
summary="分类失败",
```

或者保持 `"error"` 值不变，但在 `VALID_SENTIMENTS` 和 `VALID_URGENCIES` 中追加 `"error"` 作为合法值。`print_summary()` 已通过 `category != "error"` 过滤，当前实际不会崩溃，只是数据契约不干净。

### Fix 5：补充 openai 异常类型（P1 #5）

**文件**：[classifier.py:135-155](../workspace/task1/classifier.py#L135-L155)

```python
except openai.APITimeoutError:
    raise RuntimeError("LLM 调用超时")
except openai.APIStatusError as e:
    raise RuntimeError(f"LLM API 错误: status={e.status_code}, message={e.message}")
except openai.APIConnectionError as e:
    raise RuntimeError(f"LLM 连接错误: {e}")
# 新增：
except openai.AuthenticationError:
    raise RuntimeError("LLM 认证失败，请检查 API Key")
except openai.APIError as e:
    raise RuntimeError(f"LLM 未知错误: {e}")
```

---

## 四、不需要改的

- **串行处理**（P2 #10）：handoff 决策 #1 已确认 45 秒可接受。
- **输出路径硬编码**（P2 #8）：考试环境 CWD 固定，不改。
- **summary 长度校验**（P2 #6）：LLM 在 prompt 约束下实际遵守良好，加截断反而可能丢信息。
- **order_id 格式清洗**（P2 #7）：同依赖 prompt 约束，实际效果可接受。
