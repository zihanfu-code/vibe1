import json
import os
from datetime import date, timedelta
from unittest.mock import MagicMock

import openai
import pytest

from workspace.task2.react_agent import (
    KNOWLEDGE_BASE,
    TOOL_REGISTRY,
    ReActAgent,
    RoundRecord,
    SessionLog,
    SessionLogger,
    ToolEntry,
    _eval_ast,
    calculator,
    datetime_query,
    get_api_config,
    parse_react_output,
    search,
)


# ============================================================
# L1 数据结构测试
# ============================================================

class TestToolEntry:
    def test_create(self):
        def dummy_fn(x: str) -> str:
            return x

        t: ToolEntry = {
            "fn": dummy_fn,
            "description": "测试工具",
            "param_desc": "参数说明",
        }
        assert t["fn"]("hello") == "hello"
        assert t["description"] == "测试工具"
        assert t["param_desc"] == "参数说明"


class TestRoundRecord:
    def test_action_path(self):
        r: RoundRecord = {
            "round": 1,
            "thought": "需要搜索知识库",
            "action": "search",
            "action_input": "产品价格",
            "observation": None,
            "final_answer": None,
        }
        assert r["round"] == 1
        assert r["action"] == "search"
        assert r["final_answer"] is None

    def test_final_answer_path(self):
        r: RoundRecord = {
            "round": 1,
            "thought": "信息足够，直接回答",
            "action": None,
            "action_input": None,
            "observation": None,
            "final_answer": "答案是 42",
        }
        assert r["action"] is None
        assert r["final_answer"] == "答案是 42"


class TestSessionLog:
    def test_create(self):
        s: SessionLog = {
            "question": "测试问题",
            "rounds": [],
            "final_answer": None,
            "total_rounds": 0,
            "status": "success",
        }
        assert s["question"] == "测试问题"
        assert s["status"] == "success"
        assert s["rounds"] == []


# ============================================================
# L2 工具层测试
# ============================================================

class TestKnowledgeBase:
    def test_has_enough_entries(self):
        assert len(KNOWLEDGE_BASE) >= 20

    def test_covers_four_domains(self):
        domains = {e["domain"] for e in KNOWLEDGE_BASE}
        assert len(domains) >= 4

    def test_each_entry_has_required_keys(self):
        for entry in KNOWLEDGE_BASE:
            assert "title" in entry
            assert "content" in entry
            assert "domain" in entry


class TestSearch:
    def test_exact_match_in_title(self):
        results = search("产品 A 定价")
        assert len(results) >= 1
        assert results[0]["title"] == "产品 A 定价"

    def test_partial_match_in_content(self):
        results = search("QPS")
        assert len(results) >= 1
        assert results[0]["title"] == "电商平台部署案例"

    def test_case_insensitive(self):
        results_upper = search("QPS")
        results_lower = search("qps")
        assert len(results_upper) == len(results_lower)

    def test_no_match(self):
        results = search("火星移民计划")
        assert results == []

    def test_empty_keyword(self):
        results = search("")
        assert results == []

    def test_max_five_results(self):
        """超过 5 条匹配时只返回 5 条。"""
        results = search("产品")  # 应该匹配多条
        assert len(results) <= 5

    def test_ticket_domain_searchable(self):
        """工单知识领域可被检索。"""
        results = search("退换货")
        assert len(results) >= 1
        assert any(r["domain"] == "工单知识" for r in results)

    def test_login_issue_searchable(self):
        """账户登录问题可被检索。"""
        results = search("密码")
        assert len(results) >= 1
        titles = [r["title"] for r in results]
        assert "账户登录问题" in titles

    def test_cross_domain_search(self):
        """同一关键词可跨领域命中。"""
        results = search("企业")
        domains = {r["domain"] for r in results}
        # "企业版" 出现在 公司产品，"企业采购" 出现在 工单知识
        assert len(domains) >= 2

    def test_search_checks_title(self):
        """标题匹配也可命中。"""
        results = search("等保")
        assert len(results) >= 1
        assert results[0]["title"] == "等保 2.0 要求"

    def test_search_checks_content(self):
        """内容匹配也可命中。"""
        results = search("CRM")
        assert len(results) >= 1
        assert results[0]["title"] == "产品 B 介绍"


class TestToolRegistry:
    def test_search_registered(self):
        assert "search" in TOOL_REGISTRY
        assert TOOL_REGISTRY["search"]["fn"] is search
        assert "description" in TOOL_REGISTRY["search"]
        assert "param_desc" in TOOL_REGISTRY["search"]

    def test_calculator_registered(self):
        assert "calculator" in TOOL_REGISTRY
        assert TOOL_REGISTRY["calculator"]["fn"] is calculator
        assert "description" in TOOL_REGISTRY["calculator"]
        assert "param_desc" in TOOL_REGISTRY["calculator"]

    def test_datetime_query_registered(self):
        assert "datetime_query" in TOOL_REGISTRY
        assert TOOL_REGISTRY["datetime_query"]["fn"] is datetime_query
        assert "description" in TOOL_REGISTRY["datetime_query"]
        assert "param_desc" in TOOL_REGISTRY["datetime_query"]


# ============================================================
# L2 工具层测试 —— calculator
# ============================================================


class TestCalculator:
    def test_addition(self):
        result = calculator("1 + 2")
        assert "3" in result or result == "3"

    def test_subtraction(self):
        result = calculator("10 - 3")
        assert "7" in result or result == "7"

    def test_multiplication(self):
        result = calculator("4 * 5")
        assert "20" in result or result == "20"

    def test_division(self):
        result = calculator("10 / 4")
        assert result == "2.5"

    def test_power(self):
        result = calculator("2 ** 10")
        assert result == "1024"

    def test_parentheses(self):
        result = calculator("(1 + 2) * 3")
        assert result == "9"

    def test_negative_number(self):
        result = calculator("-5 + 3")
        assert result == "-2"

    def test_positive_number(self):
        result = calculator("+5 - 3")
        assert result == "2"

    def test_float_expression(self):
        result = calculator("3.5 * 2")
        assert result == "7.0"

    def test_division_by_zero(self):
        result = calculator("1 / 0")
        assert "除零" in result

    def test_invalid_syntax(self):
        result = calculator("1 +")
        assert "错误" in result

    def test_empty_expression(self):
        result = calculator("")
        assert "错误" in result

    def test_rejects_function_call(self):
        result = calculator("__import__('os').system('ls')")
        assert "错误" in result

    def test_rejects_builtin_call(self):
        result = calculator("eval('1+1')")
        assert "错误" in result

    def test_rejects_name(self):
        result = calculator("x + 1")
        assert "错误" in result

    def test_rejects_lambda(self):
        result = calculator("(lambda: 1)()")
        assert "错误" in result


class TestEvalAst:
    def test_raises_on_unsupported_node(self):
        import ast as ast_mod

        node = ast_mod.Name(id="x")
        with pytest.raises(TypeError, match="不支持的表达式节点"):
            _eval_ast(node)

    def test_raises_on_non_numeric_constant(self):
        import ast as ast_mod

        node = ast_mod.Constant(value="hello")
        with pytest.raises(TypeError, match="不支持的值类型"):
            _eval_ast(node)


# ============================================================
# L2 工具层测试 —— datetime_query
# ============================================================


class TestDatetimeQuery:
    def test_today_returns_valid_format(self):
        result = datetime_query("today")
        expected = date.today().strftime("%Y-%m-%d")
        assert result == expected

    def test_weekday_returns_valid_string(self):
        result = datetime_query("weekday")
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        assert result in weekdays

    def test_days_until_future(self):
        future = date.today() + timedelta(days=10)
        result = datetime_query(f"days_until:{future.strftime('%Y-%m-%d')}")
        assert "还有 10 天" in result

    def test_days_until_past(self):
        past = date.today() - timedelta(days=5)
        result = datetime_query(f"days_until:{past.strftime('%Y-%m-%d')}")
        assert "已过去 5 天" in result

    def test_days_until_today(self):
        today_str = date.today().strftime("%Y-%m-%d")
        result = datetime_query(f"days_until:{today_str}")
        assert "今天" in result

    def test_days_until_invalid_date(self):
        result = datetime_query("days_until:2025-02-30")
        assert "日期格式无效" in result

    def test_unknown_query_type(self):
        result = datetime_query("time_now")
        assert "不支持的查询类型" in result

    def test_strips_whitespace(self):
        result = datetime_query("  today  ")
        expected = date.today().strftime("%Y-%m-%d")
        assert result == expected


# ============================================================
# L3 解析层测试
# ============================================================

class TestParseAction:
    def test_standard_action(self):
        raw = (
            "Thought: 需要搜索知识库中关于产品定价的信息\n"
            "Action: search\n"
            "Action Input: 产品定价"
        )
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "search"
        assert result["action_input"] == "产品定价"
        assert result["final_answer"] is None
        assert "产品定价" in result["thought"]

    def test_thought_only_no_action(self):
        raw = "Thought: 我正在思考这个问题"
        result = parse_react_output(raw)
        assert result is None


class TestParseFinalAnswer:
    def test_standard_final_answer(self):
        raw = (
            "Thought: 信息充足，可以直接回答\n"
            "Final Answer: 产品 A 的标准版价格是 ¥999/年"
        )
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] is None
        assert result["action_input"] is None
        assert result["final_answer"] == "产品 A 的标准版价格是 ¥999/年"

    def test_final_answer_priority_over_action(self):
        raw = (
            "Thought: 需要搜索\n"
            "Action: search\n"
            "Action Input: 价格\n"
            "Final Answer: 不过我已经知道答案是 42"
        )
        result = parse_react_output(raw)
        assert result is not None
        assert result["final_answer"] == "不过我已经知道答案是 42"
        assert result["action"] is None


class TestParseEdgeCases:
    def test_empty_string(self):
        assert parse_react_output("") is None

    def test_whitespace_only(self):
        assert parse_react_output("   \n  ") is None

    def test_no_thought(self):
        raw = "Action: search\nAction Input: hello"
        result = parse_react_output(raw)
        assert result is None


# ============================================================
# L3 解析层测试 —— 宽松匹配 fallback
# ============================================================


class TestParseLoose:
    """宽松匹配：大小写不敏感、标签冒号间多余空白容错。"""

    def test_lowercase_thought_action(self):
        raw = "thought: 需要搜索\n" "action: search\n" "action input: 产品定价"
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "search"
        assert result["action_input"] == "产品定价"

    def test_uppercase_labels(self):
        raw = "THOUGHT: 需要计算\n" "ACTION: calculator\n" "ACTION INPUT: 1+1"
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "calculator"
        assert result["action_input"] == "1+1"

    def test_spaces_before_colon(self):
        raw = "Thought  : 测试\n" "Action  : search\n" "Action Input  : 关键词"
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "search"
        assert result["action_input"] == "关键词"

    def test_final_answer_extra_spaces(self):
        raw = "Thought  : 简单问题\n" "Final   Answer  : 你好，这是答案"
        result = parse_react_output(raw)
        assert result is not None
        assert result["final_answer"] == "你好，这是答案"

    def test_lowercase_final_answer(self):
        raw = "Thought: 信息足够\n" "final answer: 产品 A 价格 ¥999"
        result = parse_react_output(raw)
        assert result is not None
        assert result["final_answer"] == "产品 A 价格 ¥999"

    def test_strict_still_matches_normal_input(self):
        raw = "Thought: 搜索\nAction: search\nAction Input: 测试"
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "search"

    def test_garbled_still_fails(self):
        result = parse_react_output("这是一段完全没有格式的文字")
        assert result is None

    def test_mixed_case_with_extra_spaces(self):
        raw = (
            "thought  : 用户想知道产品信息\n"
            "Action  : search\n"
            "action   input : 产品 A 企业版"
        )
        result = parse_react_output(raw)
        assert result is not None
        assert result["action"] == "search"
        assert result["action_input"] == "产品 A 企业版"


# ============================================================
# L4 Agent 层测试
# ============================================================

MOCK_API_KEY = "sk-test-key"
MOCK_BASE_URL = "https://api.test.com/v1"


class TestGetApiConfig:
    def test_exam_vars(self, monkeypatch):
        monkeypatch.setenv("EXAM_API_KEY", "exam-key")
        monkeypatch.setenv("EXAM_BASE_URL", "https://exam.api.com")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        key, url = get_api_config()
        assert key == "exam-key"
        assert url == "https://exam.api.com"

    def test_fallback_to_openai_vars(self, monkeypatch):
        monkeypatch.delenv("EXAM_API_KEY", raising=False)
        monkeypatch.delenv("EXAM_BASE_URL", raising=False)
        monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://openai.api.com")
        key, url = get_api_config()
        assert key == "openai-key"
        assert url == "https://openai.api.com"

    def test_missing_key_exits(self, monkeypatch):
        monkeypatch.delenv("EXAM_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.setenv("EXAM_BASE_URL", "https://test.com")
        with pytest.raises(SystemExit):
            get_api_config()

    def test_missing_url_exits(self, monkeypatch):
        monkeypatch.setenv("EXAM_API_KEY", "test-key")
        monkeypatch.delenv("EXAM_BASE_URL", raising=False)
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        with pytest.raises(SystemExit):
            get_api_config()


class TestReActAgentInit:
    def test_creates_client_and_loads_prompt(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert agent.model == "exam-model-v3"
        assert agent.temperature == 0.3
        assert agent.max_rounds == 8
        assert "search" in agent.system_prompt
        assert agent.client is not None

    def test_custom_tools(self):
        def dummy_fn(x: str) -> str:
            return x

        custom_tools: dict[str, ToolEntry] = {
            "dummy": {"fn": dummy_fn, "description": "测试", "param_desc": "x"}
        }
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL, tools=custom_tools)
        assert "dummy" in agent.system_prompt
        # prompt 模板的示例部分也包含 "search"，所以只验证自定义工具被注入

    def test_custom_params(self):
        agent = ReActAgent(
            api_key=MOCK_API_KEY,
            base_url=MOCK_BASE_URL,
            model="custom-model",
            temperature=0.1,
            max_rounds=5,
        )
        assert agent.model == "custom-model"
        assert agent.temperature == 0.1
        assert agent.max_rounds == 5


class TestSystemPrompt:
    """L4 prompt 模板 —— Few-shot 示例覆盖全部工具。"""

    def test_prompt_contains_search_example(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert "产品 A 多少钱" in agent.system_prompt
        assert "Action: search" in agent.system_prompt
        assert "Action Input: 产品 A 定价" in agent.system_prompt

    def test_prompt_contains_calculator_example(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert "(100 + 50) * 3 - 20" in agent.system_prompt
        assert "Action: calculator" in agent.system_prompt

    def test_prompt_contains_datetime_query_example(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert "今天星期几" in agent.system_prompt
        assert "Action: datetime_query" in agent.system_prompt

    def test_prompt_contains_direct_answer_example(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert "Final Answer: 你好！请问有什么可以帮助你的？" in agent.system_prompt

    def test_tools_description_placeholder_replaced(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        assert "{tools_description}" not in agent.system_prompt
        assert "可用工具" in agent.system_prompt


class TestBuildToolsDescription:
    def test_includes_tool_names(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        desc = agent._build_tools_description()
        assert "search" in desc
        assert "搜索" in desc


class TestCallLLM:
    def test_happy_path(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        mock_choice = MagicMock()
        mock_choice.message.content = "Thought: 测试\nFinal Answer: 42"
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        agent.client.chat.completions.create = MagicMock(return_value=mock_response)

        result = agent._call_llm([{"role": "user", "content": "test"}])
        assert result == "Thought: 测试\nFinal Answer: 42"

    def test_timeout_raises(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent.client.chat.completions.create = MagicMock(
            side_effect=openai.APITimeoutError("timeout")
        )
        with pytest.raises(RuntimeError, match="超时"):
            agent._call_llm([{"role": "user", "content": "test"}])

    def test_api_error_raises(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        mock_error = openai.APIStatusError("error", response=MagicMock(), body=None)
        agent.client.chat.completions.create = MagicMock(side_effect=mock_error)
        with pytest.raises(RuntimeError, match="API 错误"):
            agent._call_llm([{"role": "user", "content": "test"}])

    def test_none_content_raises(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        mock_choice = MagicMock()
        mock_choice.message.content = None
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        agent.client.chat.completions.create = MagicMock(return_value=mock_response)

        with pytest.raises(RuntimeError, match="空内容"):
            agent._call_llm([{"role": "user", "content": "test"}])


class TestExecuteTool:
    def test_execute_success(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        result = agent._execute_tool("search", "产品")
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) > 0

    def test_unknown_tool(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        result = agent._execute_tool("nonexistent", "test")
        assert "未知工具" in result

    def test_tool_raises_exception(self):
        def bad_fn(x: str) -> str:
            raise ValueError("模拟错误")

        agent = ReActAgent(
            api_key=MOCK_API_KEY,
            base_url=MOCK_BASE_URL,
            tools={"bad": {"fn": bad_fn, "description": "坏工具", "param_desc": "x"}},
        )
        result = agent._execute_tool("bad", "test")
        assert "工具执行异常" in result

    def test_execute_calculator(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        result = agent._execute_tool("calculator", "(3 + 4) * 2")
        assert "14" in result

    def test_execute_datetime_query(self):
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        result = agent._execute_tool("datetime_query", "today")
        today_str = date.today().strftime("%Y-%m-%d")
        assert today_str in result


class TestRun:
    def test_final_answer_first_round(self):
        """LLM 直接返回 Final Answer，无需工具调用。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            return_value="Thought: 这是一个简单问题\nFinal Answer: 答案是 42"
        )
        session = agent.run("生命的意义是什么？")
        assert session["status"] == "success"
        assert session["final_answer"] == "答案是 42"
        assert session["total_rounds"] == 1
        assert len(session["rounds"]) == 1

    def test_tool_call_then_answer(self):
        """第一轮调用工具，第二轮给出 Final Answer。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=[
                "Thought: 需要搜索\nAction: search\nAction Input: 产品定价",
                "Thought: 信息足够\nFinal Answer: 产品 A 标准版 ¥999/年",
            ]
        )
        session = agent.run("产品 A 多少钱？")
        assert session["status"] == "success"
        assert session["final_answer"] == "产品 A 标准版 ¥999/年"
        assert session["total_rounds"] == 2
        assert len(session["rounds"]) == 2
        assert session["rounds"][0]["action"] == "search"
        assert session["rounds"][0]["observation"] is not None

    def test_calculator_tool_chain(self):
        """Agent 使用 calculator 工具完成数学计算。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=[
                "Thought: 需要计算\nAction: calculator\nAction Input: (100 + 200) * 3",
                "Thought: 结果已出\nFinal Answer: 计算结果是 900",
            ]
        )
        session = agent.run("(100 + 200) * 3 等于多少？")
        assert session["status"] == "success"
        assert session["total_rounds"] == 2
        assert session["rounds"][0]["action"] == "calculator"

    def test_datetime_query_direct(self):
        """Agent 使用 datetime_query 工具查询日期。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            return_value=(
                "Thought: 用户想知道今天日期\n"
                "Action: datetime_query\nAction Input: today"
            )
        )
        session = agent.run("今天几号？")
        assert session["rounds"][0]["action"] == "datetime_query"
        assert session["rounds"][0]["observation"] is not None

    def test_timeout_after_max_rounds(self):
        """超过 max_rounds 轮仍无 Final Answer → timeout。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL, max_rounds=3)
        # 每轮都返回 Action，永不给出 Final Answer
        agent._call_llm = MagicMock(
            return_value="Thought: 还差一点\nAction: search\nAction Input: 更多信息"
        )
        session = agent.run("复杂问题")
        assert session["status"] == "timeout"
        assert session["total_rounds"] == 3
        assert "超时" in session["final_answer"]

    def test_parse_error_returns_error(self):
        """LLM 返回无法解析的内容 → error（严格和宽松均失败，重试也失败）。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(return_value="乱七八糟的输出没有格式")
        session = agent.run("问题")
        assert session["status"] == "error"
        assert "格式无法解析" in session["final_answer"]

    def test_llm_failure_mid_session(self):
        """第 3 轮 _call_llm 抛 RuntimeError → error SessionLog，保留前 2 轮。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL, max_rounds=5)
        agent._call_llm = MagicMock(
            side_effect=[
                "Thought: 搜索\nAction: search\nAction Input: 产品定价",
                "Thought: 继续搜索\nAction: search\nAction Input: 更多信息",
                RuntimeError("LLM 调用超时"),
            ]
        )
        session = agent.run("产品 A 多少钱？")
        assert session["status"] == "error"
        assert "LLM 调用失败" in session["final_answer"]
        assert session["total_rounds"] == 2
        assert len(session["rounds"]) == 2
        assert session["rounds"][0]["action"] == "search"
        assert session["rounds"][1]["action"] == "search"


# ============================================================
# L4 Agent 层测试 —— 重试机制
# ============================================================


class TestRunRetry:
    def test_retry_succeeds_with_final_answer(self):
        """第一次解析失败，重试后 LLM 返回正确 Final Answer。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=[
                "乱七八糟没有格式",
                "Thought: 明白了\nFinal Answer: 重试后的答案",
            ]
        )
        session = agent.run("问题")
        assert session["status"] == "success"
        assert session["final_answer"] == "重试后的答案"
        assert session["total_rounds"] == 1

    def test_retry_succeeds_with_action_then_answer(self):
        """第一次解析失败，重试返回 Action，下一轮 Final Answer。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=[
                "没有格式的输出",
                "Thought: 需要搜索\nAction: search\nAction Input: 产品定价",
                "Thought: 信息足够\nFinal Answer: 产品 A ¥999/年",
            ]
        )
        session = agent.run("问题")
        assert session["status"] == "success"
        assert session["final_answer"] == "产品 A ¥999/年"
        assert session["total_rounds"] == 2
        assert session["rounds"][0]["action"] == "search"

    def test_retry_fails_twice(self):
        """第一次和重试后都无法解析 → error。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=["第一次乱码", "第二次还是乱码"]
        )
        session = agent.run("问题")
        assert session["status"] == "error"
        assert "格式无法解析" in session["final_answer"]

    def test_retry_only_used_once_per_session(self):
        """重试标志在整次会话中只允许使用一次。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        call_count = 0

        def side_effect(messages):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return "第一次乱码"
            if call_count == 2:
                return "Thought: 搜索\nAction: search\nAction Input: 关键词"
            return "Thought: 信息足够\nFinal Answer: 答案"

        agent._call_llm = MagicMock(side_effect=side_effect)
        session = agent.run("问题")
        assert session["status"] == "success"
        # 调用序列: 1=失败, 2=重试成功(action), 3=第二轮 final answer
        assert call_count == 3

    def test_loose_match_avoids_retry(self):
        """宽松匹配成功时不触发重试（只有严格和宽松都失败才重试）。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL)
        agent._call_llm = MagicMock(
            side_effect=[
                "thought: 需要搜索\n" "action: search\n" "action input: 产品定价",
                "Thought: 找到了\nFinal Answer: 答案",
            ]
        )
        session = agent.run("问题")
        assert session["status"] == "success"
        assert session["total_rounds"] == 2
        assert session["rounds"][0]["action"] == "search"

    def test_retry_does_not_consume_extra_round(self):
        """重试不额外消耗轮次，超轮判断不受影响。"""
        agent = ReActAgent(api_key=MOCK_API_KEY, base_url=MOCK_BASE_URL, max_rounds=2)
        agent._call_llm = MagicMock(
            side_effect=[
                "Thought: 搜索\nAction: search\nAction Input: A",
                "Thought: 继续\nAction: search\nAction Input: B",
            ]
        )
        session = agent.run("问题")
        assert session["status"] == "timeout"
        assert session["total_rounds"] == 2


# ============================================================
# L5 CLI + 日志测试 —— SessionLogger
# ============================================================


class TestSessionLogger:
    def test_save_creates_file(self, tmp_path):
        logger = SessionLogger(output_dir=str(tmp_path))
        session: SessionLog = {
            "question": "测试",
            "rounds": [],
            "final_answer": "答案",
            "total_rounds": 1,
            "status": "success",
        }
        log_path = logger.save(session)
        assert os.path.exists(log_path)
        with open(log_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["question"] == "测试"
        assert data["final_answer"] == "答案"

    def test_save_returns_valid_path(self, tmp_path):
        logger = SessionLogger(output_dir=str(tmp_path))
        session: SessionLog = {
            "question": "Q",
            "rounds": [],
            "final_answer": None,
            "total_rounds": 0,
            "status": "success",
        }
        log_path = logger.save(session)
        assert "agent_log_" in log_path
        assert log_path.endswith(".json")
        assert str(tmp_path) in log_path

    def test_multiple_saves_unique_filenames(self, tmp_path):
        logger = SessionLogger(output_dir=str(tmp_path))
        session: SessionLog = {
            "question": "Q",
            "rounds": [],
            "final_answer": None,
            "total_rounds": 0,
            "status": "success",
        }
        path1 = logger.save(session)
        path2 = logger.save(session)
        assert path1 != path2

    def test_custom_output_dir(self, tmp_path):
        custom = tmp_path / "logs"
        logger = SessionLogger(output_dir=str(custom))
        session: SessionLog = {
            "question": "Q",
            "rounds": [],
            "final_answer": None,
            "total_rounds": 0,
            "status": "success",
        }
        log_path = logger.save(session)
        assert os.path.exists(custom)
        assert log_path.startswith(str(custom))

    def test_default_dir_fallback(self):
        logger = SessionLogger()
        assert "output" in logger.output_dir

    def test_save_write_error_handled(self, tmp_path, monkeypatch):
        """写入失败不抛异常，打印警告。"""
        logger = SessionLogger(output_dir=str(tmp_path))
        session: SessionLog = {
            "question": "Q",
            "rounds": [],
            "final_answer": None,
            "total_rounds": 0,
            "status": "success",
        }
        # 模拟 open 失败
        monkeypatch.setattr("builtins.open", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("磁盘满")))
        log_path = logger.save(session)
        # 不抛异常，路径仍然返回
        assert isinstance(log_path, str)


# ============================================================
# L5 CLI + 日志测试 —— CLI 交互
# ============================================================


class TestCLIInteraction:
    def test_quit_exits(self, monkeypatch, capsys):
        """输入 quit 退出循环。"""
        from workspace.task2.react_agent import main

        inputs = iter(["quit"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
        monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)

        # 不实际调用 LLM，mock agent.run
        monkeypatch.setattr(
            "workspace.task2.react_agent.ReActAgent.run",
            lambda self, q: SessionLog(
                question=q, rounds=[], final_answer="ok", total_rounds=1, status="success"
            ),
        )
        main()
        captured = capsys.readouterr()
        assert "再见" in captured.out

    def test_exit_exits(self, monkeypatch, capsys):
        """输入 exit 退出循环。"""
        from workspace.task2.react_agent import main

        inputs = iter(["exit"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
        monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)
        monkeypatch.setattr(
            "workspace.task2.react_agent.ReActAgent.run",
            lambda self, q: SessionLog(
                question=q, rounds=[], final_answer="ok", total_rounds=1, status="success"
            ),
        )
        main()
        captured = capsys.readouterr()
        assert "再见" in captured.out

    def test_normal_question_runs_agent(self, monkeypatch, capsys):
        """正常问题 → agent.run 被调用，结果打印。"""
        from workspace.task2.react_agent import main

        inputs = iter(["产品 A 多少钱？", "quit"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
        monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)
        monkeypatch.setattr(
            "workspace.task2.react_agent.ReActAgent.run",
            lambda self, q: SessionLog(
                question=q,
                rounds=[{
                    "round": 1,
                    "thought": "知道了",
                    "action": None,
                    "action_input": None,
                    "observation": None,
                    "final_answer": "产品 A ¥999/年",
                }],
                final_answer="产品 A ¥999/年",
                total_rounds=1,
                status="success",
            ),
        )
        main()
        captured = capsys.readouterr()
        assert "产品 A ¥999/年" in captured.out
        assert "日志已写入" in captured.out

    def test_empty_input_reprompts(self, monkeypatch, capsys):
        """空输入不退出，重新提示。"""
        from workspace.task2.react_agent import main

        inputs = iter(["", "  ", "quit"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
        monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)
        monkeypatch.setattr(
            "workspace.task2.react_agent.ReActAgent.run",
            lambda self, q: SessionLog(
                question=q, rounds=[], final_answer="ok", total_rounds=1, status="success"
            ),
        )
        main()
        captured = capsys.readouterr()
        assert "再见" in captured.out

    def test_agent_run_exception_continues(self, monkeypatch, capsys):
        """agent.run 抛 Exception → 打印错误信息 + 循环继续。"""
        from workspace.task2.react_agent import main

        inputs = iter(["问题1", "quit"])
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
        monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)

        def mock_run(self, q):
            raise Exception("模拟失败")

        monkeypatch.setattr(
            "workspace.task2.react_agent.ReActAgent.run",
            mock_run,
        )
        main()
        captured = capsys.readouterr()
        assert "Agent 执行失败" in captured.out
        assert "模拟失败" in captured.out
        assert "再见" in captured.out

    def test_quit_case_insensitive(self, monkeypatch, capsys):
        """QUIT / Quit 等大小写变体都能退出。"""
        from workspace.task2.react_agent import main

        for word in ("QUIT", "Quit", "Exit", "EXIT"):
            inputs = iter([word])
            monkeypatch.setattr("builtins.input", lambda _: next(inputs))
            monkeypatch.setenv("EXAM_API_KEY", MOCK_API_KEY)
            monkeypatch.setenv("EXAM_BASE_URL", MOCK_BASE_URL)
            monkeypatch.setattr(
                "workspace.task2.react_agent.ReActAgent.run",
                lambda self, q: SessionLog(
                    question=q, rounds=[], final_answer="ok", total_rounds=1, status="success"
                ),
            )
            main()
            captured = capsys.readouterr()
            assert "再见" in captured.out
