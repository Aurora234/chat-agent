from abc import ABC, abstractmethod
from typing import Optional
from functools import lru_cache
from langchain_core.embeddings import Embeddings
from langchain_community.chat_models.tongyi import BaseChatModel, ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from utils.config_handler import rag_config
import os
import dotenv
dotenv.dotenv_values()




class BaseModelFactory(ABC):
    @abstractmethod
    def generate(self) -> Optional[Embeddings | BaseChatModel]:
        pass

class ChatModelFactory(BaseModelFactory):
    def generate(self) -> Optional[Embeddings | BaseChatModel]:
        return ChatTongyi(model=rag_config["chat_model_name"])

class EmbeddingModelFactory(BaseModelFactory):
    def generate(self) -> Optional[Embeddings | BaseChatModel]:
        return DashScopeEmbeddings(model=rag_config["embedding_model_name"])

def _require_dashscope_api_key() -> None:
    """在真正初始化模型前检查密钥，避免 import 阶段静默失败。"""
    if not os.getenv("DASHSCOPE_API_KEY"):
        raise EnvironmentError("缺少环境变量 DASHSCOPE_API_KEY，无法初始化模型。")

@lru_cache(maxsize=1)
def get_chat_model() -> BaseChatModel:
    """惰性获取聊天模型，并通过缓存避免重复初始化。"""
    _require_dashscope_api_key()
    return ChatModelFactory().generate()

# maxsize=1 表示最多缓存最近 1 组参数结果
@lru_cache(maxsize=1)
def get_embedding_model() -> Embeddings:
    """惰性获取 embedding 模型，并通过缓存避免重复初始化。"""
    _require_dashscope_api_key()
    return EmbeddingModelFactory().generate()


chat_model = get_chat_model()
embedding_model = get_embedding_model()


