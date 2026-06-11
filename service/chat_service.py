"""
聊天服务 — 封装对话的核心业务逻辑：消息组装、会话更新、Agent 调用。
"""

from typing import Optional

from utils.logger_handler import logger
from utils.chat_session_service import ChatSessionService
from service.file_upload_service import FileUploadService


class ChatService:
    """聊天服务类，处理单次对话请求的完整流程。"""

    def __init__(self, session_service: ChatSessionService, file_service: FileUploadService):
        self._sessions = session_service
        self._files = file_service

    # ------------------------------------------------------------------
    # 公开方法
    # ------------------------------------------------------------------

    def handle_chat(
        self,
        message: str,
        agent,
        *,
        session_id: Optional[str] = None,
        file_ids: Optional[list[str]] = None,
    ) -> dict:
        """
        处理一次完整的聊天请求。

        Args:
            message: 用户输入文本
            agent: ReactAgent 实例
            session_id: 会话 ID，为空则使用最新会话
            file_ids: 已上传文件的 ID 列表

        Returns:
            {"reply": str, "sessionId": str}
        """
        session = self._get_or_create_session(session_id)
        sid = session["id"]

        # 1. 构建用户消息（附件内容注入）
        user_content = self._build_user_content(message, file_ids)
        self._sessions.update_session_messages(sid, {"role": "user", "content": user_content})

        # 2. 调用 Agent
        messages = session.get("messages", [])
        prompt = {"messages": list(messages)}
        try:
            full_reply = agent.execute(prompt)
        except RuntimeError:
            logger.warning("Agent 因死循环防护被终止")
            full_reply = "对话处理超时，请尝试简化问题或开启新会话后重新提问。"
        except Exception:
            logger.error("Agent 执行失败", exc_info=True)
            full_reply = "服务暂时不可用，请稍后重试。"

        # 3. 落盘助手回复
        self._sessions.update_session_messages(sid, {"role": "assistant", "content": full_reply})
        self._sessions.save()

        return {"reply": full_reply, "sessionId": sid}

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _get_or_create_session(self, session_id: Optional[str]) -> dict:
        """根据 ID 取会话；不存在或为空则返回最新会话。"""
        if session_id:
            for s in self._sessions.sessions:
                if s["id"] == session_id:
                    return s
        if self._sessions.sessions:
            return self._sessions.sessions[0]
        new_s = self._sessions.create_session()
        self._sessions.save()
        return new_s

    def _build_user_content(self, message: str, file_ids: Optional[list[str]]) -> str:
        """如有附件，将文件文本注入用户消息。"""
        if not file_ids:
            return message

        file_contexts = []
        for fid in file_ids:
            info = self._files.get_file_content(fid)
            if info:
                file_contexts.append(
                    f"--- 文件: {info['name']} ---\n{info['content']}"
                )

        if not file_contexts:
            return message

        file_contexts = '\n\n'.join(file_contexts)
        return (
            "用户上传了以下文件内容，请基于文件内容回答用户问题：\n\n"
            f"{file_contexts}\n\n"
            "---\n"
            f"用户问题: {message}"
        )
