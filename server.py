
"""
FastAPI 服务器 —— 为前端提供 REST API，让 ReactAgent 支持前后端交互。

启动方式：
    python server.py
    或
    uvicorn server:app --host 0.0.0.0 --port 3000 --reload

前端 axios 配置：
    baseURL: 'http://localhost:3000'
    POST /api/chat  body: { message: "..." }
"""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
import json

from utils.bootstrap import validate_runtime
from utils.chat_session_service import ChatSessionService
from utils.logger_handler import logger
from agent.react_agent import ReactAgent

# ---------------------------------------------------------------------------
# 启动自检（与 Streamlit 共用同一套校验逻辑）
# ---------------------------------------------------------------------------
runtime_issues = validate_runtime()
if runtime_issues:
    print("❌ 启动自检失败：")
    for issue in runtime_issues:
        print(f"  - {issue}")
    exit(1)

# ---------------------------------------------------------------------------
# 全局服务实例（模块级单例）
# ---------------------------------------------------------------------------
chat_session_service = ChatSessionService()
chat_session_service.load_sessions()

# 确保至少有一个默认会话
if not chat_session_service.sessions:
    chat_session_service.create_session()
    chat_session_service.save()

# Agent 初始化较重（模型、工具、中间件），放在 lifespan 里更干净，
# 但保持与 Streamlit 一致，这里也直接初始化。
agent = ReactAgent()

# ---------------------------------------------------------------------------
# FastAPI 应用 & CORS
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动 / 关闭时的钩子。"""
    logger.info("🚀 FastAPI 服务器已启动，端口 3000")
    yield
    logger.info("🛑 FastAPI 服务器正在关闭...")


app = FastAPI(title="扫地机器人智能客服 API", version="1.0.0", lifespan=lifespan)

# 允许前端跨域访问（开发阶段放开所有来源，生产环境请收紧）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# 请求 / 响应模型
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    message: str
    sessionId: Optional[str] = None  # 不传则使用默认会话


class ChatResponse(BaseModel):
    reply: str
    sessionId: str


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def _get_or_create_session(session_id: Optional[str]) -> dict:
    """根据 sessionId 获取会话；不存在或未提供则使用最新的那个。"""
    if session_id:
        for s in chat_session_service.sessions:
            if s["id"] == session_id:
                return s
    # 兜底：返回最新会话
    if chat_session_service.sessions:
        return chat_session_service.sessions[0]
    # 极端情况：没有任何会话，当场建一个
    new_s = chat_session_service.create_session()
    chat_session_service.save()
    return new_s


# ---------------------------------------------------------------------------
# API 路由
# ---------------------------------------------------------------------------


@app.get("/api/health")
async def health_check():
    """健康检查接口。"""
    return {"status": "ok", "sessions": len(chat_session_service.sessions)}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """
    普通聊天接口（一次性返回完整回复）。

    前端调用示例：
        axios.post('/api/chat', { message: '你家扫地机器人多少钱？' })
    """
    session = _get_or_create_session(req.sessionId)
    session_id = session["id"]

    # 1. 写入用户消息
    user_msg = {"role": "user", "content": req.message}
    chat_session_service.update_session_messages(session_id, user_msg)

    # 2. 组装 agent 入参（带完整历史）
    messages = session.get("messages", [])
    prompt = {"messages": list(messages)}  # 浅拷贝，避免迭代中修改

    # 3. 流式调用 agent，收集全部片段
    try:
        response_chunks = []
        for chunk in agent.execute_stream(prompt):
            response_chunks.append(chunk)
        full_reply = "".join(response_chunks).strip()
    except Exception as e:
        logger.error(f"Agent 执行失败: {e}", exc_info=True)
        full_reply = "服务暂时不可用，请稍后重试。"

    # 4. 写入助手回复
    assistant_msg = {"role": "assistant", "content": full_reply}
    chat_session_service.update_session_messages(session_id, assistant_msg)
    chat_session_service.save()

    return ChatResponse(reply=full_reply, sessionId=session_id)


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    """
    流式聊天接口（Server-Sent Events）。

    前端调用示例：
        const response = await fetch('http://localhost:3000/api/chat/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: '...' })
        });
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            console.log(decoder.decode(value));
        }
    """
    session = _get_or_create_session(req.sessionId)
    session_id = session["id"]

    # 写入用户消息
    user_msg = {"role": "user", "content": req.message}
    chat_session_service.update_session_messages(session_id, user_msg)

    messages = session.get("messages", [])
    prompt = {"messages": list(messages)}

    async def event_generator():
        full_reply = []
        try:
            # 先发送 sessionId
            yield f"event: meta\ndata: {json.dumps({'sessionId': session_id})}\n\n"

            for chunk in agent.execute_stream(prompt):
                full_reply.append(chunk)
                # SSE 格式：data 字段为 JSON 字符串
                yield f"data: {json.dumps({'content': chunk})}\n\n"

            # 发送结束信号
            yield "event: done\ndata: {}\n\n"

        except Exception as e:
            logger.error(f"流式执行失败: {e}", exc_info=True)
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"
        finally:
            # 流结束后落盘
            reply_text = "".join(full_reply).strip()
            if reply_text:
                assistant_msg = {"role": "assistant", "content": reply_text}
                chat_session_service.update_session_messages(session_id, assistant_msg)
                chat_session_service.save()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        },
    )


# ---------------------------------------------------------------------------
# 会话管理 API
# ---------------------------------------------------------------------------


@app.get("/api/sessions")
async def list_sessions():
    """获取全部会话列表。"""
    return {
        "sessions": [
            {
                "id": s["id"],
                "title": s["title"],
                "created_at": s["created_at"],
                "updated_at": s["updated_at"],
                "message_count": len(s.get("messages", [])),
            }
            for s in chat_session_service.sessions
        ]
    }


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """获取某个会话的完整消息历史。"""
    for s in chat_session_service.sessions:
        if s["id"] == session_id:
            return {"session": s}
    return JSONResponse({"error": "会话不存在"}, status_code=404)


@app.post("/api/sessions")
async def create_session(title: str = "新对话"):
    """创建新会话。"""
    new_session = chat_session_service.create_session(title=title)
    chat_session_service.save()
    return {"session": new_session}


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除指定会话。"""
    before = len(chat_session_service.sessions)
    chat_session_service.sessions = chat_session_service.delete_session(session_id)
    after = len(chat_session_service.sessions)

    # 如果删光了，补一个空会话
    if not chat_session_service.sessions:
        chat_session_service.create_session()

    chat_session_service.save()
    return {"deleted": before != after}


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=3000, reload=True)
