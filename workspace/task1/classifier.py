import json
import os
import re
import sys
import time
from typing import TypedDict

import openai


# ============================================================
# 类型定义
# ============================================================

class RawTicket(TypedDict):
    id: str | None
    text: str | None
    channel: str | None
    priority: str | None


class InvalidTicket(RawTicket):
    reason: str


class ExtractionResult(TypedDict):
    category: str
    order_id: str | None
    product_name: str | None
    sentiment: str  # positive / neutral / negative
    urgency: str    # low / medium / high
    summary: str    # ≤15 chars


class ClassifiedTicket(RawTicket):
    category: str
    order_id: str | None
    product_name: str | None
    sentiment: str
    urgency: str
    summary: str
    processing_time_ms: float
    error_reason: str | None


# ============================================================
# 校验模块
# ============================================================

def load_tickets(filepath: str) -> list[RawTicket]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{filepath} 内容不是 JSON 数组")
    return data


def validate_ticket(ticket: RawTicket) -> str | None:
    tid = ticket.get("id")
    text = ticket.get("text")

    if not tid or not isinstance(tid, str) or tid.strip() == "":
        return "工单 ID 为空或非字符串"

    if text is None or not isinstance(text, str) or text.strip() == "":
        return "工单文本为空"

    if len(text.strip()) < 10:
        return f"工单文本过短（{len(text.strip())} 字，需 ≥ 10）"

    return None


def split_tickets(tickets: list[RawTicket]) -> tuple[list[RawTicket], list[InvalidTicket]]:
    valid: list[RawTicket] = []
    invalid: list[InvalidTicket] = []

    for t in tickets:
        reason = validate_ticket(t)
        if reason is None:
            valid.append(t)
        else:
            invalid.append(InvalidTicket(
                id=t.get("id"),
                text=t.get("text"),
                channel=t.get("channel"),
                priority=t.get("priority"),
                reason=reason,
            ))

    return valid, invalid


# ============================================================
# LLM 模块
# ============================================================

VALID_CATEGORIES = ["订单与物流", "退换货与退款", "账户与登录", "产品咨询", "投诉与建议"]
VALID_SENTIMENTS = {"positive", "neutral", "negative"}
VALID_URGENCIES = {"low", "medium", "high"}

SYSTEM_PROMPT = "你是一个专业的客服工单分类助手。请严格按照要求的 JSON 格式输出分类结果，不要输出任何其他内容。"


def get_api_config() -> tuple[str, str]:
    api_key = os.environ.get("EXAM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    base_url = os.environ.get("EXAM_BASE_URL") or os.environ.get("OPENAI_BASE_URL")

    if not api_key:
        print("错误：未设置 API Key（请设置 EXAM_API_KEY 或 OPENAI_API_KEY）", file=sys.stderr)
        sys.exit(1)
    if not base_url:
        print("错误：未设置 Base URL（请设置 EXAM_BASE_URL 或 OPENAI_BASE_URL）", file=sys.stderr)
        sys.exit(1)

    return api_key, base_url


def load_prompt_template(filepath: str) -> str:
    if not os.path.exists(filepath):
        print(f"错误：Prompt 模板文件不存在: {filepath}", file=sys.stderr)
        sys.exit(1)
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def build_prompt(template: str, ticket_text: str) -> str:
    return template.replace("{ticket_text}", ticket_text)


def create_client(api_key: str, base_url: str) -> openai.OpenAI:
    return openai.OpenAI(api_key=api_key, base_url=base_url, timeout=30.0)


def call_llm(client: openai.OpenAI, prompt: str) -> str:
    try:
        response = client.chat.completions.create(
            model="exam-model-v3",
            temperature=0.1,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
    except openai.APITimeoutError:
        raise RuntimeError("LLM 调用超时")
    except openai.APIStatusError as e:
        raise RuntimeError(f"LLM API 错误: status={e.status_code}, message={e.message}")
    except openai.APIConnectionError as e:
        raise RuntimeError(f"LLM 连接错误: {e}")

    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("LLM 返回空响应")
    return content


def parse_llm_response(raw: str) -> ExtractionResult:
    # 尝试从 markdown 代码块中提取 JSON
    md_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", raw)
    if md_match:
        json_str = md_match.group(1).strip()
    else:
        # 查找第一个 { ... } 块
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            json_str = json_match.group(0)
        else:
            raise ValueError(f"无法从响应中提取 JSON，原始响应前 100 字符: {raw[:100]}")

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败: {e}")

    # 校验必填字段
    for field in ("category", "sentiment", "urgency", "summary"):
        if field not in data or not data[field]:
            raise ValueError(f"缺少必填字段或字段为空: {field}")

    # 校验字段值合法性
    if data["category"] not in VALID_CATEGORIES:
        raise ValueError(f"非法类别: '{data['category']}'（合法值: {VALID_CATEGORIES}）")
    if data["sentiment"] not in VALID_SENTIMENTS:
        raise ValueError(f"非法情感值: '{data['sentiment']}'（合法值: {sorted(VALID_SENTIMENTS)}）")
    if data["urgency"] not in VALID_URGENCIES:
        raise ValueError(f"非法紧急度: '{data['urgency']}'（合法值: {sorted(VALID_URGENCIES)}）")

    return ExtractionResult(
        category=data["category"],
        order_id=data.get("order_id") or None,
        product_name=data.get("product_name") or None,
        sentiment=data["sentiment"],
        urgency=data["urgency"],
        summary=data["summary"],
    )


# ============================================================
# 分类模块（编排层）
# ============================================================

def classify_ticket(
    ticket: RawTicket,
    template: str,
    client: openai.OpenAI,
    max_retries: int = 2,
) -> ClassifiedTicket:
    t_start = time.perf_counter()
    last_error: str | None = None
    text = ticket.get("text") or ""

    for attempt in range(max_retries + 1):
        try:
            prompt = build_prompt(template, text)
            raw = call_llm(client, prompt)
            result = parse_llm_response(raw)
            t_end = time.perf_counter()
            return ClassifiedTicket(
                id=ticket.get("id"),
                text=ticket.get("text"),
                channel=ticket.get("channel"),
                priority=ticket.get("priority"),
                category=result["category"],
                order_id=result["order_id"],
                product_name=result["product_name"],
                sentiment=result["sentiment"],
                urgency=result["urgency"],
                summary=result["summary"],
                processing_time_ms=(t_end - t_start) * 1000,
                error_reason=None,
            )
        except Exception as e:
            last_error = str(e)
            if attempt < max_retries:
                continue

    t_end = time.perf_counter()
    return ClassifiedTicket(
        id=ticket.get("id"),
        text=ticket.get("text"),
        channel=ticket.get("channel"),
        priority=ticket.get("priority"),
        category="error",
        order_id=None,
        product_name=None,
        sentiment="error",
        urgency="error",
        summary="error",
        processing_time_ms=(t_end - t_start) * 1000,
        error_reason=last_error,
    )


# ============================================================
# 分类模块（编排层）—— 批量
# ============================================================

def classify_all(valid_tickets: list[RawTicket]) -> list[ClassifiedTicket]:
    api_key, base_url = get_api_config()
    client = create_client(api_key, base_url)
    template = load_prompt_template("workspace/task1/prompts/classify.txt")

    results: list[ClassifiedTicket] = []
    for i, ticket in enumerate(valid_tickets):
        tid = ticket.get("id", "?")
        print(f"[{i + 1}/{len(valid_tickets)}] 分类 {tid} ...", file=sys.stderr)
        result = classify_ticket(ticket, template, client)
        results.append(result)

    return results


# ============================================================
# 报告模块
# ============================================================

def write_invalid_output(invalid: list[InvalidTicket]) -> None:
    os.makedirs("output", exist_ok=True)
    try:
        with open("output/invalid_tickets.json", "w", encoding="utf-8") as f:
            json.dump(invalid, f, indent=2, ensure_ascii=False)
    except OSError as e:
        print(f"写入 invalid_tickets.json 失败: {e}", file=sys.stderr)


def write_classified_output(classified: list[ClassifiedTicket]) -> None:
    os.makedirs("output", exist_ok=True)
    try:
        with open("output/classified_tickets.json", "w", encoding="utf-8") as f:
            json.dump(classified, f, indent=2, ensure_ascii=False)
    except OSError as e:
        print(f"写入 classified_tickets.json 失败: {e}", file=sys.stderr)


def print_summary(classified: list[ClassifiedTicket]) -> None:
    # 1. 类别分布（含 error），降序
    from collections import Counter
    category_counts = Counter(t["category"] for t in classified)
    print("=" * 40)
    print("一、类别分布")
    print("=" * 40)
    for cat, cnt in category_counts.most_common():
        print(f"  {cat}: {cnt} 条")

    # 2. 紧急工单列表
    print("\n" + "=" * 40)
    print("二、紧急工单（urgency=high）")
    print("=" * 40)
    urgent = [t for t in classified if t["urgency"] == "high"]
    if urgent:
        for t in urgent:
            print(f"  [{t['id']}] {t['summary']}")
    else:
        print("  （无）")

    # 3. 情感分布（排除 error），百分比保留 1 位小数
    print("\n" + "=" * 40)
    print("三、情感分布（排除 error 工单）")
    print("=" * 40)
    non_error = [t for t in classified if t["category"] != "error"]
    total = len(non_error)
    if total > 0:
        sentiment_counts = Counter(t["sentiment"] for t in non_error)
        for sent in ["positive", "neutral", "negative"]:
            cnt = sentiment_counts.get(sent, 0)
            pct = cnt / total * 100
            print(f"  {sent}: {cnt} 条 ({pct:.1f}%)")
    else:
        print("  （无有效工单）")

    # 4. 耗时 Top 3
    print("\n" + "=" * 40)
    print("四、耗时 Top 3")
    print("=" * 40)
    sorted_by_time = sorted(classified, key=lambda t: t["processing_time_ms"], reverse=True)
    for i, t in enumerate(sorted_by_time[:3]):
        print(f"  {i + 1}. [{t['id']}] {t['processing_time_ms']:.0f} ms")


# ============================================================
# 主入口
# ============================================================

def main() -> None:
    try:
        tickets = load_tickets("data/tickets.json")
    except FileNotFoundError:
        print("错误：找不到 data/tickets.json，请确认文件路径", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"错误：tickets.json 格式非法 - {e}", file=sys.stderr)
        sys.exit(1)

    valid, invalid = split_tickets(tickets)

    print(f"加载 {len(tickets)} 条工单：{len(valid)} 条有效，{len(invalid)} 条无效")
    for inv in invalid:
        print(f"  [无效] {inv.get('id', '(无ID)')} — {inv['reason']}")

    write_invalid_output(invalid)

    if not valid:
        print("错误：没有有效工单可供分类", file=sys.stderr)
        sys.exit(1)

    classified = classify_all(valid)
    write_classified_output(classified)

    print(f"\n分类完成：{len(classified)} 条工单已写入 output/classified_tickets.json")
    if invalid:
        print("无效工单已写入 output/invalid_tickets.json")

    print_summary(classified)


if __name__ == "__main__":
    main()
