import json
import time
from unittest.mock import MagicMock, patch

import pytest

from workspace.task1.classifier import (
    ClassifiedTicket,
    ExtractionResult,
    InvalidTicket,
    RawTicket,
    build_prompt,
    classify_all,
    classify_ticket,
    load_tickets,
    parse_llm_response,
    print_summary,
    split_tickets,
    validate_ticket,
    write_classified_output,
    write_invalid_output,
)


# ============================================================
# 类型定义测试
# ============================================================

class TestTypedDicts:
    def test_raw_ticket_create(self):
        t: RawTicket = {"id": "TKT-001", "text": "测试工单", "channel": "在线", "priority": None}
        assert t["id"] == "TKT-001"
        assert t["text"] == "测试工单"

    def test_invalid_ticket_create(self):
        t: InvalidTicket = {"id": "TKT-001", "text": "测试", "channel": None, "priority": None, "reason": "ID 为空"}
        assert t["reason"] == "ID 为空"

    def test_extraction_result_create(self):
        r: ExtractionResult = {
            "category": "退换货与退款",
            "order_id": "8823",
            "product_name": "手机",
            "sentiment": "negative",
            "urgency": "high",
            "summary": "屏幕裂痕要求退货",
        }
        assert r["category"] == "退换货与退款"

    def test_classified_ticket_create(self):
        t: ClassifiedTicket = {
            "id": "TKT-001",
            "text": "测试",
            "channel": None,
            "priority": None,
            "category": "账户与登录",
            "order_id": None,
            "product_name": None,
            "sentiment": "neutral",
            "urgency": "low",
            "summary": "密码重置问题",
            "processing_time_ms": 1234.5,
            "error_reason": None,
        }
        assert t["processing_time_ms"] == 1234.5
        assert t["error_reason"] is None


# ============================================================
# 校验模块测试
# ============================================================

class TestValidateTicket:
    def test_valid_ticket(self):
        t: RawTicket = {"id": "TKT-001", "text": "我的订单什么时候到？", "channel": "在线", "priority": None}
        assert validate_ticket(t) is None

    def test_empty_id(self):
        t: RawTicket = {"id": "", "text": "订单查询问题需要处理", "channel": "在线", "priority": None}
        assert validate_ticket(t) == "工单 ID 为空或非字符串"

    def test_none_id(self):
        t: RawTicket = {"id": None, "text": "订单查询问题需要处理", "channel": "在线", "priority": None}
        assert validate_ticket(t) == "工单 ID 为空或非字符串"

    def test_whitespace_id(self):
        t: RawTicket = {"id": "   ", "text": "订单查询问题需要处理", "channel": "在线", "priority": None}
        assert validate_ticket(t) == "工单 ID 为空或非字符串"

    def test_null_text(self):
        t: RawTicket = {"id": "TKT-014", "text": None, "channel": "邮件", "priority": None}
        assert validate_ticket(t) == "工单文本为空"

    def test_empty_text(self):
        t: RawTicket = {"id": "TKT-014", "text": "", "channel": "邮件", "priority": None}
        assert validate_ticket(t) == "工单文本为空"

    def test_text_too_short(self):
        t: RawTicket = {"id": "TKT-013", "text": "退款", "channel": "App", "priority": None}
        reason = validate_ticket(t)
        assert reason is not None
        assert "过短" in reason

    def test_text_exactly_10_chars(self):
        t: RawTicket = {"id": "TKT-100", "text": "申请退款处理中请等待", "channel": "App", "priority": None}
        assert validate_ticket(t) is None


class TestLoadTickets:
    def test_load_valid_file(self, tmp_path):
        data = [{"id": "T-1", "text": "测试工单", "channel": "在线", "priority": None}]
        f = tmp_path / "tickets.json"
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        result = load_tickets(str(f))
        assert len(result) == 1
        assert result[0]["id"] == "T-1"

    def test_load_non_list_raises(self, tmp_path):
        f = tmp_path / "bad.json"
        f.write_text('{"not": "a list"}', encoding="utf-8")
        with pytest.raises(ValueError, match="不是 JSON 数组"):
            load_tickets(str(f))


class TestSplitTickets:
    def test_split_mixed(self):
        tickets: list[RawTicket] = [
            {"id": "T-1", "text": "订单查询问题需要处理", "channel": "在线", "priority": None},
            {"id": "", "text": "订单查询问题需要处理", "channel": "在线", "priority": None},
            {"id": "T-3", "text": "退款", "channel": "App", "priority": None},
            {"id": "T-4", "text": None, "channel": "邮件", "priority": None},
            {"id": "T-5", "text": "产品咨询问题请问这个怎么用", "channel": "App", "priority": None},
        ]
        valid, invalid = split_tickets(tickets)
        assert len(valid) == 2
        assert len(invalid) == 3
        assert valid[0]["id"] == "T-1"
        assert valid[1]["id"] == "T-5"
        assert invalid[0]["reason"] == "工单 ID 为空或非字符串"
        assert "过短" in invalid[1]["reason"]
        assert invalid[2]["reason"] == "工单文本为空"


# ============================================================
# LLM 模块测试
# ============================================================

class TestBuildPrompt:
    def test_replace_placeholder(self):
        result = build_prompt("分类：{ticket_text}", "测试工单")
        assert result == "分类：测试工单"

    def test_replace_multiple_occurrences(self):
        result = build_prompt("文本：{ticket_text}\n内容：{ticket_text}", "你好")
        assert result == "文本：你好\n内容：你好"


class TestParseLLMResponse:
    def test_plain_json(self):
        raw = '{"category": "退换货与退款", "order_id": "8823", "product_name": "手机", "sentiment": "negative", "urgency": "high", "summary": "屏幕裂痕要求退货"}'
        result = parse_llm_response(raw)
        assert result["category"] == "退换货与退款"
        assert result["order_id"] == "8823"
        assert result["sentiment"] == "negative"
        assert result["urgency"] == "high"

    def test_json_with_markdown_wrapper(self):
        raw = '```json\n{"category": "订单与物流", "order_id": null, "product_name": null, "sentiment": "neutral", "urgency": "medium", "summary": "物流查询"}\n```'
        result = parse_llm_response(raw)
        assert result["category"] == "订单与物流"
        assert result["order_id"] is None

    def test_json_with_text_before_after(self):
        raw = '分类结果如下：\n{"category": "产品咨询", "order_id": null, "product_name": "蓝牙耳机", "sentiment": "neutral", "urgency": "low", "summary": "产品参数咨询"}\n以上是结果。'
        result = parse_llm_response(raw)
        assert result["category"] == "产品咨询"
        assert result["product_name"] == "蓝牙耳机"

    def test_missing_required_field(self):
        raw = '{"category": "订单与物流", "sentiment": "neutral", "urgency": "low"}'
        with pytest.raises(ValueError, match="缺少必填字段"):
            parse_llm_response(raw)

    def test_empty_required_field(self):
        raw = '{"category": "", "sentiment": "neutral", "urgency": "low", "summary": "test"}'
        with pytest.raises(ValueError, match="缺少必填字段"):
            parse_llm_response(raw)

    def test_invalid_category(self):
        raw = '{"category": "其他问题", "sentiment": "neutral", "urgency": "low", "summary": "test"}'
        with pytest.raises(ValueError, match="非法类别"):
            parse_llm_response(raw)

    def test_invalid_sentiment(self):
        raw = '{"category": "产品咨询", "sentiment": "angry", "urgency": "low", "summary": "test"}'
        with pytest.raises(ValueError, match="非法情感值"):
            parse_llm_response(raw)

    def test_invalid_urgency(self):
        raw = '{"category": "产品咨询", "sentiment": "neutral", "urgency": "critical", "summary": "test"}'
        with pytest.raises(ValueError, match="非法紧急度"):
            parse_llm_response(raw)

    def test_optional_fields_missing_filled_with_none(self):
        raw = '{"category": "产品咨询", "sentiment": "neutral", "urgency": "low", "summary": "测试摘要"}'
        result = parse_llm_response(raw)
        assert result["order_id"] is None
        assert result["product_name"] is None

    def test_no_json_at_all(self):
        raw = "这不是一个 JSON 响应"
        with pytest.raises(ValueError, match="无法从响应中提取 JSON"):
            parse_llm_response(raw)

    def test_malformed_json(self):
        raw = '{"category": "产品咨询", "sentiment": neutral, "urgency": "low", "summary": "test"}'
        with pytest.raises(ValueError, match="JSON 解析失败"):
            parse_llm_response(raw)


# ============================================================
# 分类模块测试
# ============================================================

class TestClassifyTicket:
    def _make_mock_client(self, response_text: str):
        """构造一个 mock openai client，返回指定文本。"""
        client = MagicMock()
        choice = MagicMock()
        choice.message.content = response_text
        client.chat.completions.create.return_value.choices = [choice]
        return client

    def _make_valid_ticket(self) -> RawTicket:
        return {"id": "TKT-001", "text": "订单 #8823 三天没发货", "channel": "在线客服", "priority": None}

    def _make_valid_llm_json(self) -> str:
        return json.dumps({
            "category": "订单与物流",
            "order_id": "8823",
            "product_name": None,
            "sentiment": "negative",
            "urgency": "medium",
            "summary": "订单延迟发货",
        }, ensure_ascii=False)

    def test_happy_path(self):
        client = self._make_mock_client(self._make_valid_llm_json())
        template = "分类：{ticket_text}"
        ticket = self._make_valid_ticket()

        result = classify_ticket(ticket, template, client)

        assert result["category"] == "订单与物流"
        assert result["order_id"] == "8823"
        assert result["error_reason"] is None
        assert result["processing_time_ms"] >= 0

    def test_retry_on_first_failure_then_succeed(self):
        client = MagicMock()
        # 第一次调用抛出异常，第二次返回正常
        client.chat.completions.create.side_effect = [
            RuntimeError("网络超时"),
            self._make_mock_client(self._make_valid_llm_json()).chat.completions.create.return_value,
        ]
        template = "分类：{ticket_text}"
        ticket = self._make_valid_ticket()

        result = classify_ticket(ticket, template, client, max_retries=2)

        assert result["category"] == "订单与物流"
        assert result["error_reason"] is None
        assert client.chat.completions.create.call_count == 2

    def test_all_retries_exhausted(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = RuntimeError("LLM 持续失败")
        template = "分类：{ticket_text}"
        ticket = self._make_valid_ticket()

        result = classify_ticket(ticket, template, client, max_retries=2)

        assert result["category"] == "error"
        assert result["sentiment"] == "error"
        assert result["urgency"] == "error"
        assert result["summary"] == "error"
        assert result["error_reason"] == "LLM 持续失败"
        assert result["processing_time_ms"] >= 0
        assert client.chat.completions.create.call_count == 3  # 1 initial + 2 retries

    def test_timing_is_recorded(self):
        client = self._make_mock_client(self._make_valid_llm_json())
        template = "分类：{ticket_text}"
        ticket = self._make_valid_ticket()

        t0 = time.perf_counter()
        result = classify_ticket(ticket, template, client)
        t1 = time.perf_counter()

        # 耗时应该在实际耗时范围内
        assert 0 <= result["processing_time_ms"] <= (t1 - t0) * 1000 + 100


# ============================================================
# classify_all 批量分类测试
# ============================================================

class TestClassifyAll:
    def _make_result(self, tid: str) -> ClassifiedTicket:
        return ClassifiedTicket(
            id=tid, text="测试", channel=None, priority=None,
            category="产品咨询", order_id=None, product_name=None,
            sentiment="neutral", urgency="low", summary="测试摘要",
            processing_time_ms=100.0, error_reason=None,
        )

    @patch("workspace.task1.classifier.classify_ticket")
    @patch("workspace.task1.classifier.load_prompt_template")
    @patch("workspace.task1.classifier.create_client")
    @patch("workspace.task1.classifier.get_api_config")
    def test_processes_all_tickets(
        self, mock_config, mock_client_factory, mock_load, mock_classify,
    ):
        mock_config.return_value = ("k", "http://x")
        mock_client_factory.return_value = MagicMock()
        mock_load.return_value = "tmpl"
        mock_classify.side_effect = lambda t, tmpl, cl: self._make_result(t["id"])

        tickets: list[RawTicket] = [
            {"id": "T-1", "text": "a", "channel": None, "priority": None},
            {"id": "T-2", "text": "b", "channel": None, "priority": None},
            {"id": "T-3", "text": "c", "channel": None, "priority": None},
        ]

        results = classify_all(tickets)

        assert len(results) == 3
        assert [r["id"] for r in results] == ["T-1", "T-2", "T-3"]
        assert mock_classify.call_count == 3

    @patch("workspace.task1.classifier.classify_ticket")
    @patch("workspace.task1.classifier.load_prompt_template")
    @patch("workspace.task1.classifier.create_client")
    @patch("workspace.task1.classifier.get_api_config")
    def test_empty_list_returns_empty(
        self, mock_config, mock_client_factory, mock_load, mock_classify,
    ):
        mock_config.return_value = ("k", "http://x")
        mock_client_factory.return_value = MagicMock()
        mock_load.return_value = "tmpl"

        results = classify_all([])
        assert results == []
        mock_classify.assert_not_called()


# ============================================================
# 报告模块测试
# ============================================================

class TestWriteInvalidOutput:
    def test_writes_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        invalid: list[InvalidTicket] = [
            {"id": "", "text": "测试", "channel": None, "priority": None, "reason": "ID 为空"},
        ]
        write_invalid_output(invalid)

        out = tmp_path / "output" / "invalid_tickets.json"
        assert out.exists()
        data = json.loads(out.read_text("utf-8"))
        assert len(data) == 1
        assert data[0]["reason"] == "ID 为空"

    def test_writes_empty_list(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        write_invalid_output([])

        out = tmp_path / "output" / "invalid_tickets.json"
        assert out.exists()
        data = json.loads(out.read_text("utf-8"))
        assert data == []


class TestWriteClassifiedOutput:
    def _make_ticket(self, tid: str) -> ClassifiedTicket:
        return ClassifiedTicket(
            id=tid, text="测试", channel=None, priority=None,
            category="订单与物流", order_id=None, product_name=None,
            sentiment="neutral", urgency="low", summary="摘要",
            processing_time_ms=150.0, error_reason=None,
        )

    def test_writes_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        classified = [self._make_ticket("T-1"), self._make_ticket("T-2")]
        write_classified_output(classified)

        out = tmp_path / "output" / "classified_tickets.json"
        assert out.exists()
        data = json.loads(out.read_text("utf-8"))
        assert len(data) == 2
        assert data[0]["processing_time_ms"] == 150.0
        assert data[0]["error_reason"] is None

    def test_writes_empty_list(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        write_classified_output([])

        out = tmp_path / "output" / "classified_tickets.json"
        assert out.exists()
        assert json.loads(out.read_text("utf-8")) == []


class TestPrintSummary:
    def _make_ticket(self, tid: str, category: str, sentiment: str,
                     urgency: str, summary: str, ms: float,
                     error_reason: str | None = None) -> ClassifiedTicket:
        return ClassifiedTicket(
            id=tid, text="测试", channel=None, priority=None,
            category=category, order_id=None, product_name=None,
            sentiment=sentiment, urgency=urgency, summary=summary,
            processing_time_ms=ms, error_reason=error_reason,
        )

    def test_all_four_sections_present(self, capsys):
        tickets = [
            self._make_ticket("T-1", "产品咨询", "neutral", "low", "咨询摘要", 120.0),
            self._make_ticket("T-2", "投诉与建议", "negative", "high", "投诉摘要", 500.0),
            self._make_ticket("T-3", "产品咨询", "positive", "medium", "好评摘要", 80.0),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        assert "一、类别分布" in out
        assert "二、紧急工单" in out
        assert "三、情感分布" in out
        assert "四、耗时 Top 3" in out

    def test_category_count_descending(self, capsys):
        tickets = [
            self._make_ticket("T-1", "产品咨询", "neutral", "low", "s1", 100.0),
            self._make_ticket("T-2", "产品咨询", "neutral", "low", "s2", 100.0),
            self._make_ticket("T-3", "订单与物流", "neutral", "low", "s3", 100.0),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        # 产品咨询（2条）应在订单与物流（1条）前面
        pos_consult = out.index("产品咨询")
        pos_order = out.index("订单与物流")
        assert pos_consult < pos_order

    def test_urgent_tickets_listed(self, capsys):
        tickets = [
            self._make_ticket("T-1", "订单与物流", "negative", "high", "紧急工单", 200.0),
            self._make_ticket("T-2", "产品咨询", "neutral", "low", "普通工单", 100.0),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        assert "T-1" in out
        assert "紧急工单" in out

    def test_no_urgent_shows_empty(self, capsys):
        tickets = [
            self._make_ticket("T-1", "产品咨询", "neutral", "low", "普通", 100.0),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        assert "（无）" in out

    def test_sentiment_excludes_error(self, capsys):
        tickets = [
            self._make_ticket("T-1", "产品咨询", "positive", "low", "s1", 100.0),
            self._make_ticket("T-2", "error", "error", "error", "error", 200.0, error_reason="失败"),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        # error 工单不计入情感分布
        assert "positive: 1 条 (100.0%)" in out

    def test_top3_by_time(self, capsys):
        tickets = [
            self._make_ticket("T-fast", "产品咨询", "neutral", "low", "快", 50.0),
            self._make_ticket("T-mid", "产品咨询", "neutral", "low", "中", 150.0),
            self._make_ticket("T-slow", "产品咨询", "neutral", "low", "慢", 300.0),
            self._make_ticket("T-fast2", "产品咨询", "neutral", "low", "快2", 75.0),
        ]
        print_summary(tickets)
        out = capsys.readouterr().out

        # "慢"应排第一，"中"第二，"快2"第三
        pos_slow = out.index("T-slow")
        pos_mid = out.index("T-mid")
        pos_fast2 = out.index("T-fast2")
        assert pos_slow < pos_mid < pos_fast2
