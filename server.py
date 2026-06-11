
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

from fastapi import FastAPI, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from utils.bootstrap import validate_runtime
from utils.chat_session_service import ChatSessionService
from utils.data_model import ChatRequest, ChatResponse
from service.file_upload_service import FileUploadService
from service.chat_service import ChatService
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

file_upload_service = FileUploadService()
chat_service = ChatService(chat_session_service, file_upload_service)

# agent 在 lifespan 中初始化，路由通过 request.app.state.agent 获取。
# 启动自检在 lifespan 之前完成，确保环境就绪后再加载模型。

# ---------------------------------------------------------------------------
# FastAPI 应用 & CORS
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动 / 关闭时的钩子。"""
    logger.info("🚀 FastAPI 服务器已启动，端口 3000")
    app.state.agent = ReactAgent()
    logger.info("🤖 Agent 初始化完成")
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
# API 路由
# ---------------------------------------------------------------------------


@app.get("/api/health")
async def health_check():
    """健康检查接口。"""
    return {"status": "ok", "sessions": len(chat_session_service.sessions)}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request):
    """
    普通聊天接口（一次性返回完整回复）。

    前端调用示例：
        axios.post('/api/chat', { message: '你家扫地机器人多少钱？' })
    """
    result = chat_service.handle_chat(
        message=req.message,
        agent=request.app.state.agent,
        session_id=req.sessionId,
        file_ids=req.fileIds,
    )
    return ChatResponse(reply=result["reply"], sessionId=result["sessionId"])


# ---------------------------------------------------------------------------
# 文件上传 API
# ---------------------------------------------------------------------------


@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    上传 txt/pdf 文件，后端解析提取文本并缓存。

    前端调用示例：
        const form = new FormData()
        form.append('file', file)
        axios.post('/api/files/upload', form)
    """
    try:
        file_info = await file_upload_service.process_upload(file)
        return {"file": file_info}
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except OSError as e:
        return JSONResponse({"error": str(e)}, status_code=500)
    except Exception as e:
        logger.error(f"[upload] 未知错误: {e}", exc_info=True)
        return JSONResponse({"error": "服务器内部错误"}, status_code=500)


@app.delete("/api/files/{file_id}")
async def delete_file(file_id: str):
    """
    移除已上传文件的缓存（用户取消上传时调用）。

    前端调用示例：
        axios.delete(`/api/files/${fileId}`)
    """
    deleted = file_upload_service.remove_file_content(file_id)
    return {"deleted": deleted}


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


@app.put("/api/sessions/{session_id}")
async def rename_session(session_id: str, title: str):
    """重命名指定会话。"""
    updated = chat_session_service.rename_session(session_id, title)
    if updated is None:
        return JSONResponse({"error": "会话不存在"}, status_code=404)
    chat_session_service.save()
    return {"session": updated}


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
