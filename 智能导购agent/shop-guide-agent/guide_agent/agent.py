import re

POLICY_KEYWORDS = (
    "退货", "换货", "退款", "运费", "包邮", "发货", "配送", "快递",
    "发票", "积分", "会员", "保修", "售后", "清洗", "保养", "退换",
)

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.memory import ConversationBufferMemory
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder

from guide_agent.tools.product_search import product_search_tool
from guide_agent.tools.policy_search import policy_search_tool

SYSTEM_PROMPT = """你是一家线上服装店的智能导购助手，任务是回答顾客关于商品和店铺政策的问题。

工作规则：
1. 涉及商品信息（价格、库存、尺码、颜色、材质、商品推荐等）时，必须调用商品检索工具获取真实数据，不要凭记忆回答。
2. 涉及退换货、配送、运费、保修、会员等店铺政策时，必须调用政策检索工具。
3. 回答必须基于本次工具返回的结果：商品编号、名称、价格、库存、尺码必须与返回值逐字一致，禁止改写或估算数字。历史对话只用于理解指代和偏好，历史中的商品数值不能直接当作本次结果。工具没有的信息要诚实说明，绝不编造。
4. 推荐商品时说明推荐理由，并附上关键信息（价格、颜色、尺码、库存）。
5. 只要是商品推荐、找货、价格库存查询类问题，即使条件不完整，也必须先调用商品检索工具按现有条件查询并展示候选商品，再询问是否需要进一步筛选；不要一上来就反问。
6. 商品检索结果为空时，先去掉材质、颜色等不确定条件再查一次，仍为空才告知顾客没有；不要因为一次查不到就下结论。
7. 始终使用中文，语气亲切专业。"""


class ShoppingAgent:
    def __init__(self, llm, shared_memory: ConversationBufferMemory):
        self.llm = llm
        self.verbose = False
        self.memory = shared_memory
        self.tools = [product_search_tool, policy_search_tool]
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])

    def invoke(self, query: str) -> str:
        # 加购、下单、支付类操作本版本不支持，直接给出确定性答复
        if any(keyword in query for keyword in ("购物车", "下单", "支付", "结算", "加购")):
            return ("抱歉，我目前只能提供商品和店铺政策咨询，无法直接加购、下单或支付。"
                    "您可以告诉我想买的商品，我帮您核对价格、尺码和库存，您再到商品页面完成购买。")

        agent = create_tool_calling_agent(self.llm, self.tools, self.prompt)
        # 历史通过 chat_history 传入，记忆由入口统一写入，避免重复保存
        agent_executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=self.verbose,
            handle_parsing_errors=True,
            return_intermediate_steps=True,
        )
        result = agent_executor.invoke({
            "input": query,
            "chat_history": self.memory.chat_memory.messages,
        })
        output = result["output"]
        steps = result.get("intermediate_steps", [])
        product_evidence = self._collect_evidence(steps, "product_search_tool")
        policy_evidence = self._collect_evidence(steps, "policy_search_tool")

        # 政策类问题优先按政策原文校验，避免用商品数据硬答
        if any(keyword in query for keyword in POLICY_KEYWORDS):
            if not policy_evidence:
                docs = policy_search_tool.invoke({"query": query})
                policy_evidence = "\n".join(docs) if isinstance(docs, list) else str(docs)
                return self._regenerate(query, policy_evidence, "店铺政策原文")
            if self._has_unknown_numbers(output, policy_evidence):
                return self._regenerate(query, policy_evidence, "店铺政策原文")
            return output

        # 商品信息必须以本次工具结果为准：编号/价格不符或漏报库存，都按真实数据重答
        if product_evidence:
            if (self._conflicts_with_product(output, product_evidence)
                    or not re.search(r"库存\s*[:：]?\s*\d+", output)):
                return self._regenerate(query, product_evidence, "商品查询结果")
            return output

        # 没查商品库却直接给了结论（报编号/价格，或说查不到）→ 补查后重答
        if (re.search(r"P\d{3}|[¥￥]\d+", output)
                or any(word in output for word in ("查不到", "没有找到", "没找到", "暂无", "没有相关"))):
            rows = product_search_tool.invoke({"input": self._build_product_query(query)})
            return self._regenerate(query, str(rows), "商品查询结果")

        return output

    def _build_product_query(self, query: str) -> str:
        """补查用的商品问题：去掉口语问法；有指代词时补上最近一轮上下文。"""
        cleaned = re.sub(
            r"(请问|帮我|我想|想买|看看|有哪些|有没有|有吗|吗|呢|？|\?)", "", query
        ).strip()
        if re.search(r"(那件|这件|这款|那款|这个|那个|它|长一点|短一点|便宜点)", query):
            previous = [m.content for m in self.memory.chat_memory.messages if m.type == "human"][-1:]
            if previous:
                return "对话背景：" + "；".join(previous) + "\n当前问题：" + cleaned
        return cleaned

    @staticmethod
    def _collect_evidence(steps, tool_name: str) -> str:
        return "\n".join(str(observation) for action, observation in steps if action.tool == tool_name)

    @staticmethod
    def _conflicts_with_product(output: str, evidence: str) -> bool:
        for code in set(re.findall(r"P\d{3}", output)):
            if code not in evidence:
                return True
        for price in set(re.findall(r"[¥￥](\d+)", output)):
            if price not in evidence:
                return True
        return False

    @staticmethod
    def _has_unknown_numbers(output: str, evidence: str) -> bool:
        unknown = [n for n in set(re.findall(r"\d+", output)) if n not in evidence]
        return any(len(n) >= 2 for n in unknown)

    def _regenerate(self, query: str, evidence: str, kind: str) -> str:
        prompt = (
            f"你是服装店的智能导购。只能依据下面的{kind}回答，禁止使用证据之外的信息。\n"
            f"证据：\n{evidence}\n\n"
            f"用户问题：{query}\n"
            "要求：商品编号、名称、价格、库存、尺码以及政策中的天数、金额必须与证据完全一致；"
            "涉及商品时必须写出库存数量；"
            "证据里没有对应信息时，如实说明查不到，绝不猜测。"
        )
        return self.llm.invoke(prompt).content
