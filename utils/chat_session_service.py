import json
import os
import uuid
from datetime import datetime

from utils.path_tool import get_abs_path
from utils.config_handler import agent_config
from utils.logger_handler import logger

SESSION_STORE_PATH = get_abs_path(agent_config["chat_history_path"])


class ChatSessionService:
    def __init__(self):
        # self.sessions_path = get_abs_path(agent_config["chat_history_path"])
        """
        sessions -> list(dict)
        example:
          [
              {
                "id": "336f40ada81140f599bb619c76c03230",
                "title": "新对话",
                "created_at": "2026-05-27T22:27:14",
                "updated_at": "2026-05-27T22:44:58",
                "messages": []
              }
              ...
          ]
        """
        self.sessions = []

    def _session_title_from_messages(self, messages: list[dict]) -> str:
        """用第一条用户消息生成会话标题，避免侧边栏全是“新对话”。"""
        for message in messages:
            if message.get("role") == "user":
                content = (message.get("content") or "").strip()
                if content:
                    return content[:24] + ("..." if len(content) > 24 else "")
        return "新对话"

    def load_sessions(self, sessions_path: str = SESSION_STORE_PATH):
        """从本地 JSON 文件读取全部历史会话。"""
        os.makedirs(os.path.dirname(sessions_path), exist_ok=True)
        if not os.path.exists(sessions_path):
            with open(sessions_path, "w", encoding="utf-8"):
                logger.warning(f"[load_sessions] 会话历史文件不存在，现已创建。")
                return
        try:
            with open(sessions_path, "r", encoding="utf-8") as f:
                self.sessions = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"[load_sessions] 读取历史会话文件失败: {e}")

    def save(self, path: str = SESSION_STORE_PATH) -> None:
        """把当前会话列表整体写回本地。"""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.sort()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.sessions, f, ensure_ascii=False, indent=2)

    def create_session(self, title: str = "新对话") -> dict:
        """创建一个新的空会话对象。"""
        now = datetime.now().isoformat(timespec="seconds")
        new_session = {
            "id": uuid.uuid4().hex,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "messages": [],
        }
        self.sessions.insert(0, new_session)
        return new_session


    def sort(self, func=lambda item: item.get("updated_at", "")) -> list[dict]:
        """按最近更新时间倒序排列，最新会话放最上面。"""
        self.sessions = sorted(self.sessions, key=func, reverse=True)

    def update_session_messages(self, session_id, message: dict) -> dict:
        """在保留元信息的前提下，刷新会话消息和标题。"""
        new_session = {}
        for session in self.sessions:
            if session["id"] == session_id:
                new_session = session
        new_session["messages"].append(message)
        new_session["updated_at"] = datetime.now().isoformat(timespec="seconds")
        if not new_session["title"] or new_session["title"] == "新对话":
            new_session["title"] = self._session_title_from_messages(new_session["messages"])
        return new_session

    def rename_session(self, session_id: str, new_title: str) -> dict | None:
        """重命名指定会话。"""
        for session in self.sessions:
            if session["id"] == session_id:
                session["title"] = new_title
                session["updated_at"] = datetime.now().isoformat(timespec="seconds")
                return session
        return None

    def delete_session(self, session_id: str) -> list[dict]:
        """删除指定会话。"""
        self.sessions = [session for session in self.sessions if session["id"] != session_id]
        self.sort()
        return self.sessions

#
# def _session_title_from_messages(messages: list[dict]) -> str:
#     """用第一条用户消息生成会话标题，避免侧边栏全是“新对话”。"""
#     for message in messages:
#         if message.get("role") == "user":
#             content = (message.get("content") or "").strip()
#             if content:
#                 return content[:24] + ("..." if len(content) > 24 else "")
#     return "新对话"
#
#
# def load_sessions() -> list[dict]:
#     """从本地 JSON 文件读取全部历史会话。"""
#     os.makedirs(os.path.dirname(SESSION_STORE_PATH), exist_ok=True)
#     if not os.path.exists(SESSION_STORE_PATH):
#         return []
#
#     with open(SESSION_STORE_PATH, "r", encoding="utf-8") as f:
#         data = json.load(f)
#     if not isinstance(data, list):
#         return []
#     return data
#
#
# def save_sessions(sessions: list[dict]) -> None:
#     """把当前会话列表整体写回本地。"""
#     os.makedirs(os.path.dirname(SESSION_STORE_PATH), exist_ok=True)
#     with open(SESSION_STORE_PATH, "w", encoding="utf-8") as f:
#         json.dump(sessions, f, ensure_ascii=False, indent=2)
#
#
# def create_session(title: str = "新对话") -> dict:
#     """创建一个新的空会话对象。"""
#     now = datetime.now().isoformat(timespec="seconds")
#     return {
#         "id": uuid.uuid4().hex,
#         "title": title,
#         "created_at": now,
#         "updated_at": now,
#         "messages": [],
#     }
#
#
# def upsert_session(sessions: list[dict], session: dict) -> list[dict]:
#     """按 session_id 更新或插入会话。"""
#     updated = []
#     found = False
#     for item in sessions:
#         if item["id"] == session["id"]:
#             updated.append(session)
#             found = True
#         else:
#             updated.append(item)
#     if not found:
#         updated.append(session)
#     return updated
#
#
# def sort_sessions(sessions: list[dict]) -> list[dict]:
#     """按最近更新时间倒序排列，最新会话放最上面。"""
#     return sorted(sessions, key=lambda item: item.get("updated_at", ""), reverse=True)
#
#
# def update_session_messages(session: dict, messages: list[dict]) -> dict:
#     """在保留元信息的前提下，刷新会话消息和标题。"""
#     updated = dict(session)
#     updated["messages"] = messages
#     updated["updated_at"] = datetime.now().isoformat(timespec="seconds")
#     updated["title"] = _session_title_from_messages(messages)
#     return updated
#
#
# def delete_session(sessions: list[dict], session_id: str) -> list[dict]:
#     """删除指定会话。"""
#     return [session for session in sessions if session["id"] != session_id]

# if not sessions:
#     sessions = sort_sessions(load_sessions())
#     if not sessions:
#         sessions = [create_session()]
#         save_sessions(sessions)
