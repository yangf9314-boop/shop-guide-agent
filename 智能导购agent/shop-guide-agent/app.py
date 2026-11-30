import logging
import os
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from langchain.memory import ConversationBufferWindowMemory

from guide_agent.config import create_llm
from guide_agent.router import (
    SemanticRouter,
    PRODUCT_ROUTE_NAME,
    CHITCHAT_ROUTE_NAME,
)
from guide_agent.chain import create_chitchat_chain
from guide_agent.agent import ShoppingAgent
from guide_agent.memory_store import MemoryStore

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("shop-guide")

LLM = create_llm()
SEMANTIC_ROUTER = SemanticRouter()
# 全局一个 SQLite 存储实例，每次请求按 session_id 隔离读写
SESSION_STORE = MemoryStore()

app = FastAPI(title="智能导购助手")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# 公开演示的调用额度上限，防止他人无限制消耗 API 额度
DAILY_GLOBAL_LIMIT = int(os.getenv("DAILY_GLOBAL_LIMIT", "100"))
DAILY_PER_IP_LIMIT = int(os.getenv("DAILY_PER_IP_LIMIT", "15"))
MAX_MESSAGE_LEN = int(os.getenv("MAX_MESSAGE_LEN", "300"))

_quota_lock = Lock()
_quota_day = date.today()
_quota_global = 0
_quota_by_ip: dict[str, int] = defaultdict(int)


def consume_quota(client_ip: str) -> str | None:
    """消耗一次调用额度；超限时返回提示文案，否则返回 None。"""
    global _quota_day, _quota_global, _quota_by_ip
    with _quota_lock:
        today = date.today()
        if today != _quota_day:
            _quota_day = today
            _quota_global = 0
            _quota_by_ip = defaultdict(int)

        if (
            _quota_global >= DAILY_GLOBAL_LIMIT
            or _quota_by_ip[client_ip] >= DAILY_PER_IP_LIMIT
        ):
            return "今天的演示额度已经用完了，明天再来试试吧。想看实现细节可以直接查看项目源码。"

        _quota_global += 1
        _quota_by_ip[client_ip] += 1
    return None


class ChatRequest(BaseModel):
    message: str
    # 前端首次不传则后端自动生成，后续请求必须带回
    session_id: str | None = None


def handle_query(query: str, memory: ConversationBufferWindowMemory) -> dict:
    """路由分发用户提问，记忆由外部注入并统一维护。"""
    guided_route = SEMANTIC_ROUTER.guide(query)

    if guided_route == CHITCHAT_ROUTE_NAME:
        chitchat_chain = create_chitchat_chain(LLM, memory)
        response = chitchat_chain.invoke({"input": query})
        content = response.content
    else:
        agent = ShoppingAgent(LLM, memory)
        content = agent.invoke(query)

    # 记忆在入口统一写入 SQLite，Memory 内部只做运行时传递
    memory.chat_memory.add_user_message(query)
    memory.chat_memory.add_ai_message(content)

    return {
        "response": content,
        "type": guided_route,
    }


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/chat")
def chat(body: ChatRequest, request: Request):
    # 平台会经反向代理转发，优先取 X-Forwarded-For 的第一段作为访客 IP
    client_ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if not client_ip:
        client_ip = request.client.host if request.client else "unknown"

    if len(body.message) > MAX_MESSAGE_LEN:
        return JSONResponse(content={
            "response": f"问题太长啦，请控制在 {MAX_MESSAGE_LEN} 字以内。",
            "session_id": body.session_id,
        })

    # 超过演示额度直接返回提示，不触发任何模型调用
    quota_message = consume_quota(client_ip)
    if quota_message:
        return JSONResponse(content={"response": quota_message, "session_id": body.session_id})

    # 1. session_id 兜底：前端没传就生成一个（新用户）
    session_id = body.session_id or str(uuid.uuid4())
    log.info("[%s] User message: %s", session_id[:8], body.message)

    # 2. 从 SQLite 读该 session 最近 5 轮历史
    history = SESSION_STORE.read_recent(session_id, n_rounds=5)

    # 3. 构造 Memory 并预加载历史
    session_memory = ConversationBufferWindowMemory(k=5, return_messages=True)
    if history:
        session_memory.chat_memory.add_messages(history)

    # 4. 执行业务逻辑，Memory 自动追加本轮对话
    result = handle_query(body.message, session_memory)

    # 5. 本轮 user + ai 追加到 SQLite（长期持久化）
    SESSION_STORE.append_round(session_id, body.message, result["response"])
    log.info("[%s] Bot response: %s", session_id[:8], result["response"])

    # 6. 返回 session_id，前端存下来下次带回
    return JSONResponse(content={**result, "session_id": session_id})


@app.post("/api/chat/clear")
def clear_session(body: ChatRequest):
    if body.session_id:
        SESSION_STORE.clear(body.session_id)
        return JSONResponse(content={"ok": True})
    return JSONResponse(content={"ok": False, "error": "no session_id"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=5001, reload=True)
