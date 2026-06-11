# ---------------------------------------------------------------------------
# 请求 / 响应模型
# ---------------------------------------------------------------------------
from pydantic import BaseModel
from typing import Optional, List


class ChatRequest(BaseModel):
    message: str
    sessionId: Optional[str] = None  # 不传则使用默认会话
    fileIds: Optional[List[str]] = None  # 引用已上传的文件


class ChatResponse(BaseModel):
    reply: str
    sessionId: str
