"""迷你 ReAct Agent —— 从零实现，不依赖任何 Agent 框架。"""

import ast
import json
import operator
import os
import re
import sys
from datetime import date, datetime, timezone
from typing import Any, Callable, TypedDict

import openai


# ============================================================
# L1 数据结构
# ============================================================

class ToolEntry(TypedDict):
    fn: Callable
    description: str
    param_desc: str


class RoundRecord(TypedDict):
    round: int
    thought: str
    action: str | None
    action_input: str | None
    observation: str | None
    final_answer: str | None


class SessionLog(TypedDict):
    question: str
    rounds: list[RoundRecord]
    final_answer: str | None
    total_rounds: int
    status: str  # "success" | "timeout" | "error"


# ============================================================
# L2 工具层
# ============================================================

KNOWLEDGE_BASE: list[dict] = [
    # ======== 领域：公司产品（7 条）========
    {"title": "产品 A 定价", "content": "产品 A 标准版 ¥999/年，专业版 ¥1999/年，企业版 ¥4999/年", "domain": "公司产品"},
    {"title": "产品 A 功能", "content": "产品 A 支持数据分析、报表导出、API 集成、团队协作、权限管理", "domain": "公司产品"},
    {"title": "产品 A 系统要求", "content": "产品 A 支持 Windows 10+、macOS 12+、Linux（Ubuntu 20.04+/CentOS 8+），浏览器推荐 Chrome 100+ 或 Edge 100+", "domain": "公司产品"},
    {"title": "产品 A 部署方式", "content": "产品 A 支持私有化部署、SaaS 云端、混合云三种部署方式，私有化部署最低需 4 核 8G 服务器", "domain": "公司产品"},
    {"title": "产品 B 介绍", "content": "产品 B 是面向中小企业的轻量级 CRM，支持客户管理、销售漏斗、任务提醒，标准版 ¥299/年", "domain": "公司产品"},
    {"title": "产品 A 售后政策", "content": "产品 A 提供 7×12 小时在线客服支持，企业版含专属客户经理 + 30 分钟紧急响应 SLA", "domain": "公司产品"},
    {"title": "公司基本信息", "content": "我司成立于 2018 年，总部位于深圳，在北京、上海、杭州设有分公司，员工规模 800+", "domain": "公司产品"},
    # ======== 领域：行业标准（7 条）========
    {"title": "数据安全合规", "content": "个人信息保护法要求企业收集用户数据前需获得明确同意，违规最高罚款 5000 万元", "domain": "行业标准"},
    {"title": "软件测试标准", "content": "GB/T 15532 标准要求单元测试覆盖率不低于 80%，集成测试覆盖核心链路", "domain": "行业标准"},
    {"title": "个人信息出境标准", "content": "《个人信息出境标准合同办法》规定向境外提供个人信息需通过安全评估或签订标准合同，2023 年 6 月起施行", "domain": "行业标准"},
    {"title": "等保 2.0 要求", "content": "网络安全等级保护 2.0 要求信息系统按等级进行安全防护，三级系统需每年至少一次测评", "domain": "行业标准"},
    {"title": "ISO 27001 认证", "content": "ISO/IEC 27001 是国际信息安全管理体系标准，认证周期通常 3-6 个月，证书有效期 3 年", "domain": "行业标准"},
    {"title": "GDPR 合规", "content": "欧盟 GDPR 条例规定违规企业最高可被罚全球年营业额 4% 或 2000 万欧元（取高者），数据主体有权要求删除个人数据", "domain": "行业标准"},
    {"title": "软件供应链安全", "content": "GB/T 43698-2024《软件供应链安全要求》对软件物料清单、开源组件管理、漏洞响应提出了明确规范", "domain": "行业标准"},
    # ======== 领域：客户案例（6 条）========
    {"title": "某银行合作案例", "content": "某大型银行采用产品 A 企业版后，数据处理效率提升 40%，年成本降低 200 万元", "domain": "客户案例"},
    {"title": "电商平台部署案例", "content": "某电商平台在双11期间使用产品 A 专业版，稳定处理 50 万 QPS 峰值流量", "domain": "客户案例"},
    {"title": "医疗机构部署案例", "content": "某三甲医院采用产品 A 搭建数据中台，整合 HIS、LIS、PACS 等 12 个业务系统，日处理病历数据 30 万条", "domain": "客户案例"},
    {"title": "制造业客户案例", "content": "某汽车零部件厂商通过产品 B CRM 系统管理 200+ 经销商，销售线索转化率提升 25%", "domain": "客户案例"},
    {"title": "教育行业案例", "content": "某双一流高校部署产品 A 专业版用于科研数据管理，支撑 50+ 实验室、300+ 研究项目的数据协作", "domain": "客户案例"},
    {"title": "政府部门案例", "content": "某省会城市政务服务中心使用产品 A 企业版，实现 32 个部门数据互通，审批时限压缩 60%", "domain": "客户案例"},
    # ======== 领域：工单知识（4 条）========
    {"title": "发货时效", "content": "标准订单付款后 48 小时内发货，定制商品需 3-5 个工作日，大促期间可能延迟 1-2 天", "domain": "工单知识"},
    {"title": "退换货政策", "content": "支持 7 天无理由退换货（需商品完好），质量问题 15 天内免费换新，退货运费由平台承担（质量问题）或用户承担（非质量问题）", "domain": "工单知识"},
    {"title": "账户登录问题", "content": "连续 5 次输错密码将锁定账号 30 分钟，可通过绑定手机号或邮箱重置密码，如未收到重置邮件请检查垃圾邮件箱", "domain": "工单知识"},
    {"title": "企业采购流程", "content": "支持企业批量采购，100 套以上享专属折扣，需联系企业客户经理获取报价，可开具增值税专用发票", "domain": "工单知识"},
]


def search(keyword: str) -> list[dict]:
    """在硬编码知识库中做子串匹配，返回最多 5 条 {title, content, domain}。"""
    keyword_lower = keyword.strip().lower()
    if not keyword_lower:
        return []
    results: list[dict] = []
    for entry in KNOWLEDGE_BASE:
        if keyword_lower in entry["title"].lower() or keyword_lower in entry["content"].lower():
            results.append({
                "title": entry["title"],
                "content": entry["content"],
                "domain": entry["domain"],
            })
        if len(results) >= 5:
            break
    return results


def calculator(expression: str) -> str:
    """使用 ast 模块安全计算数学表达式，返回计算结果或错误信息。"""
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        result = _eval_ast(tree.body)
        return str(result)
    except SyntaxError:
        return "错误：表达式语法无效"
    except ZeroDivisionError:
        return "错误：除零"
    except (ValueError, TypeError) as e:
        return f"错误：{e}"


def _eval_ast(node: ast.AST) -> int | float:
    """递归求值 AST 节点，仅允许白名单运算符。

    拒绝 Call / Import / Attribute / Name 等不安全节点。
    """
    _operators: dict[type, Any] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise TypeError(f"不支持的值类型: {type(node.value).__name__}")
    if isinstance(node, ast.BinOp):
        return _operators[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    if isinstance(node, ast.UnaryOp):
        return _operators[type(node.op)](_eval_ast(node.operand))
    raise TypeError(f"不支持的表达式节点: {type(node).__name__}")


def datetime_query(query_type: str) -> str:
    """查询日期时间，支持 today / weekday / days_until:<YYYY-MM-DD>。"""
    today = date.today()
    q = query_type.strip()

    if q == "today":
        return today.strftime("%Y-%m-%d")
    if q == "weekday":
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        return weekdays[today.weekday()]
    if q.startswith("days_until:"):
        date_str = q.split(":", 1)[1].strip()
        try:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return "错误：日期格式无效，请使用 YYYY-MM-DD 格式"
        delta = (target - today).days
        if delta > 0:
            return f"距离 {date_str} 还有 {delta} 天"
        if delta < 0:
            return f"距离 {date_str} 已过去 {abs(delta)} 天"
        return "就是今天！"
    return f"错误：不支持的查询类型 '{query_type}'，支持: today, weekday, days_until:<YYYY-MM-DD>"


TOOL_REGISTRY: dict[str, ToolEntry] = {
    "search": {
        "fn": search,
        "description": "搜索内置知识库，输入关键词字符串，返回匹配条目列表（最多 5 条）",
        "param_desc": "关键词字符串",
    },
    "calculator": {
        "fn": calculator,
        "description": "安全计算数学表达式，支持 + - * / ** () 运算",
        "param_desc": "数学表达式字符串，例如 (3 + 5) * 2",
    },
    "datetime_query": {
        "fn": datetime_query,
        "description": "查询日期时间信息，支持 today（今天日期）、weekday（星期几）、days_until:<YYYY-MM-DD>（距离目标日期天数）",
        "param_desc": "查询类型: today, weekday, 或 days_until:<YYYY-MM-DD>",
    },
}


# ============================================================
# L3 解析层
# ============================================================

_RE_THOUGHT = re.compile(r"Thought:\s*(.+?)(?=\n(?:Action|Final\s*Answer):|$)", re.DOTALL)
_RE_ACTION = re.compile(r"Action:\s*(.+?)(?=\n(?:Action Input|Thought|Final\s*Answer):|$)", re.DOTALL)
_RE_ACTION_INPUT = re.compile(r"Action Input:\s*(.+?)(?=\n(?:Thought|Action|Final\s*Answer):|$)", re.DOTALL)
_RE_FINAL_ANSWER = re.compile(r"Final\s*Answer:\s*(.*)", re.DOTALL)

# 宽松正则：大小写不敏感、标签与冒号之间允许多余空白
_RE_THOUGHT_LOOSE = re.compile(
    r"(?i)Thought\s*:\s*(.+?)(?=\n(?:Action|Final\s*Answer)\s*:|$)", re.DOTALL
)
_RE_ACTION_LOOSE = re.compile(
    r"(?i)Action\s*:\s*(.+?)(?=\n(?:Action\s*Input|Thought|Final\s*Answer)\s*:|$)", re.DOTALL
)
_RE_ACTION_INPUT_LOOSE = re.compile(
    r"(?i)Action\s*Input\s*:\s*(.+?)(?=\n(?:Thought|Action|Final\s*Answer)\s*:|$)", re.DOTALL
)
_RE_FINAL_ANSWER_LOOSE = re.compile(
    r"(?i)Final\s*Answer\s*:\s*(.*)", re.DOTALL
)


def _parse_with(raw: str, thought_re, action_re, action_input_re, final_re) -> dict | None:
    """用给定正则模式解析 ReAct 输出。"""
    m_thought = thought_re.search(raw)
    if not m_thought:
        return None
    thought = m_thought.group(1).strip()

    m_final = final_re.search(raw)
    m_action = action_re.search(raw)
    m_action_input = action_input_re.search(raw)

    if m_final:
        return {
            "thought": thought,
            "action": None,
            "action_input": None,
            "final_answer": m_final.group(1).strip(),
        }

    if m_action and m_action_input:
        return {
            "thought": thought,
            "action": m_action.group(1).strip(),
            "action_input": m_action_input.group(1).strip(),
            "final_answer": None,
        }

    return None


def parse_react_output(raw: str) -> dict | None:
    """解析 ReAct 输出 —— 先严格正则，失败则宽松 fallback。

    返回:
        Action 路径: {"thought": ..., "action": ..., "action_input": ..., "final_answer": None}
        Final Answer 路径: {"thought": ..., "action": None, "action_input": None, "final_answer": ...}
        解析失败: None
    """
    if not raw or not raw.strip():
        return None

    result = _parse_with(raw, _RE_THOUGHT, _RE_ACTION, _RE_ACTION_INPUT, _RE_FINAL_ANSWER)
    if result is not None:
        return result

    return _parse_with(
        raw, _RE_THOUGHT_LOOSE, _RE_ACTION_LOOSE, _RE_ACTION_INPUT_LOOSE, _RE_FINAL_ANSWER_LOOSE
    )


# ============================================================
# L4 Agent 层
# ============================================================

PROMPT_DIR = os.path.join(os.path.dirname(__file__), "prompts")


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


class ReActAgent:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = "exam-model-v3",
        temperature: float = 0.3,
        max_rounds: int = 8,
        tools: dict[str, ToolEntry] | None = None,
    ):
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=30.0)
        self.model = model
        self.temperature = temperature
        self.max_rounds = max_rounds
        self.tools = tools if tools is not None else TOOL_REGISTRY
        self.system_prompt = self._load_system_prompt()

    def _load_system_prompt(self) -> str:
        prompt_path = os.path.join(PROMPT_DIR, "react_system.txt")
        if not os.path.exists(prompt_path):
            print(f"错误：Prompt 模板文件不存在: {prompt_path}", file=sys.stderr)
            sys.exit(1)
        with open(prompt_path, "r", encoding="utf-8") as f:
            template = f.read()
        tools_desc = self._build_tools_description()
        return template.replace("{tools_description}", tools_desc)

    def _build_tools_description(self) -> str:
        lines = ["可用工具："]
        for name, entry in self.tools.items():
            lines.append(f"- {name}: {entry['description']}")
            lines.append(f"  参数: {entry['param_desc']}")
        return "\n".join(lines)

    def _call_llm(self, messages: list[dict[str, Any]]) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.temperature,
            )
        except openai.APITimeoutError:
            raise RuntimeError("LLM 调用超时")
        except openai.APIStatusError as e:
            raise RuntimeError(f"LLM API 错误: {e}")
        content = response.choices[0].message.content
        if content is None:
            raise RuntimeError("LLM 返回空内容")
        return content

    def _execute_tool(self, name: str, input_str: str) -> str:
        if name not in self.tools:
            return f"错误：未知工具 '{name}'"
        try:
            result = self.tools[name]["fn"](input_str)
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return f"错误：工具执行异常 - {e}"

    def _retry_on_parse_failure(
        self, messages: list[dict[str, Any]], raw: str
    ) -> str:
        """解析失败时重试 LLM（最多 1 次），追加格式提示后重新调用。"""
        messages.append({"role": "assistant", "content": raw})
        messages.append({
            "role": "user",
            "content": (
                "你的输出格式不正确。请严格按照以下格式重新输出：\n\n"
                "如果需要调用工具：\n"
                "Thought: <思考过程>\n"
                "Action: <工具名>\n"
                "Action Input: <参数>\n\n"
                "如果可以回答问题：\n"
                "Thought: <思考过程>\n"
                "Final Answer: <答案>"
            ),
        })
        return self._call_llm(messages)

    def run(self, question: str) -> SessionLog:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": question},
        ]
        rounds: list[RoundRecord] = []
        retry_used = False

        try:
            for i in range(1, self.max_rounds + 1):
                raw = self._call_llm(messages)
                parsed = parse_react_output(raw)

                if parsed is None and not retry_used:
                    retry_used = True
                    raw = self._retry_on_parse_failure(messages, raw)
                    parsed = parse_react_output(raw)

                if parsed is None:
                    record: RoundRecord = {
                        "round": i,
                        "thought": raw[:200] if raw else "",
                        "action": None,
                        "action_input": None,
                        "observation": None,
                        "final_answer": "[错误] LLM 输出格式无法解析",
                    }
                    rounds.append(record)
                    return SessionLog(
                        question=question,
                        rounds=rounds,
                        final_answer="[错误] LLM 输出格式无法解析",
                        total_rounds=i,
                        status="error",
                    )

                if parsed["final_answer"] is not None:
                    record = RoundRecord(
                        round=i,
                        thought=parsed["thought"],
                        action=None,
                        action_input=None,
                        observation=None,
                        final_answer=parsed["final_answer"],
                    )
                    rounds.append(record)
                    return SessionLog(
                        question=question,
                        rounds=rounds,
                        final_answer=parsed["final_answer"],
                        total_rounds=i,
                        status="success",
                    )

                # Action path
                tool_result = self._execute_tool(parsed["action"], parsed["action_input"])
                record = RoundRecord(
                    round=i,
                    thought=parsed["thought"],
                    action=parsed["action"],
                    action_input=parsed["action_input"],
                    observation=tool_result,
                    final_answer=None,
                )
                rounds.append(record)
                messages.append({"role": "assistant", "content": raw})
                messages.append({"role": "user", "content": f"Observation: {tool_result}"})
        except RuntimeError as e:
            return SessionLog(
                question=question,
                rounds=rounds,
                final_answer=f"[错误] LLM 调用失败: {e}",
                total_rounds=len(rounds),
                status="error",
            )

        # 超轮
        return SessionLog(
            question=question,
            rounds=rounds,
            final_answer="[超时] 未能得出结论",
            total_rounds=self.max_rounds,
            status="timeout",
        )


# ============================================================
# L5 CLI + 日志
# ============================================================

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


class SessionLogger:
    """会话日志管理器，负责将 SessionLog 写入 JSON 文件。"""

    def __init__(self, output_dir: str | None = None):
        self.output_dir = output_dir or OUTPUT_DIR

    def save(self, session: SessionLog) -> str:
        """写入日志文件，返回文件路径。写入失败时打印警告但不抛异常。"""
        os.makedirs(self.output_dir, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        log_path = os.path.join(self.output_dir, f"agent_log_{timestamp}.json")
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump(session, f, indent=2, ensure_ascii=False)
        except OSError as e:
            print(f"警告：日志写入失败 - {e}")
        return log_path


def print_round(record: RoundRecord) -> None:
    """逐轮打印 Thought → Action → Observation 的完整过程。"""
    print(f"\n{'─' * 50}")
    print(f"第 {record['round']} 轮")
    print(f"{'─' * 50}")

    thought = record["thought"]
    if len(thought) > 80:
        thought = thought[:80] + "..."
    print(f"  Thought: {thought}")

    if record["action"]:
        print(f"  Action: {record['action']}")
        print(f"  Action Input: {record['action_input']}")

    if record["observation"]:
        obs = record["observation"]
        if len(obs) > 120:
            obs = obs[:120] + "..."
        print(f"  Observation: {obs}")

    if record["final_answer"]:
        print(f"\n{'=' * 50}")
        print(f"  Final Answer: {record['final_answer']}")
        print(f"{'=' * 50}")


def main() -> None:
    api_key, base_url = get_api_config()
    agent = ReActAgent(api_key=api_key, base_url=base_url)
    logger = SessionLogger()

    print("ReAct Agent 已就绪，请输入你的问题（输入 quit 退出）：")
    print(f"可用工具: {', '.join(agent.tools.keys())}")
    print()

    try:
        while True:
            question = input("> ").strip()
            if not question:
                continue
            if question.lower() in ("quit", "exit"):
                print("再见！")
                break

            print(f"\n问题: {question}")
            try:
                session = agent.run(question)
            except Exception as e:
                print(f"\n错误：Agent 执行失败 - {e}")
                continue

            for record in session["rounds"]:
                print_round(record)

            if session["status"] == "timeout":
                print(f"\n{'=' * 50}")
                print(f"  {session['final_answer']}")
                print(f"{'=' * 50}")

            print(f"\n状态: {session['status']} | 总轮次: {session['total_rounds']}")

            log_path = logger.save(session)
            print(f"\n日志已写入: {log_path}")
    except KeyboardInterrupt:
        print("\n再见！")


if __name__ == "__main__":
    main()
