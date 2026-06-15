# 扫地机器人智能客服

基于 RAG（检索增强生成）的智能客服系统，面向扫地机器人/扫拖一体机用户，提供产品咨询、故障排查、维护建议和使用报告生成。

## 项目内容

- **智能问答**：基于知识库（pdf/txt）的 RAG 检索回答，覆盖选购、故障、维护等场景
- **使用报告**：根据外部数据生成用户月度/年度使用报告，包含效率分析、耗材状态、对比数据
- **多轮对话**：支持上下文记忆的多轮对话，会话持久化存储；超过 30 轮自动压缩历史
- **前后端分离**：Streamlit 图形界面 + FastAPI REST API，可接入任意前端项目
- **文件上传**：支持上传 txt/pdf 文件，后端自动解析文本，AI 基于文件内容回答
- **天气查询**：集成 OpenWeather API，支持全国城市天气实时查询

## 快速开始

### 环境要求

- Python 3.10+
- 阿里云 DashScope API Key（聊天模型 + 嵌入模型）
- OpenWeather API Key（天气查询）

### 安装

```bash
# 克隆项目后进入目录
cd agent_project

# 创建并激活 conda 环境
conda create -n langchain python=3.10
conda activate langchain

# 安装依赖
pip install -r requirements.txt
```

### 配置

编辑项目根目录的 `.env` 文件：

```env
DASHSCOPE_API_KEY=你的阿里云API Key
OPENWEATHER_API_KEY=你的OpenWeather API Key
```

### 启动

**方式一：Streamlit 图形界面**（http://localhost:8501）

```bash
streamlit run app.py
```

**方式二：FastAPI 后端**（http://localhost:3000，供前端项目调用）

```bash
python server.py
# 或
uvicorn server:app --host 0.0.0.0 --port 3000 --reload
```

### 加载知识库

首次运行前，将知识文档（pdf/txt）放入 `data/` 目录，然后执行：

```bash
python -c "from rag.vector_store import VectorStoreService; VectorStoreService().load_documents()"
```

系统会自动分片并存入向量库，通过 md5 去重避免重复写入。

## 查看数据库

### ChromaDB 向量库

向量库持久化在 `chroma_db/` 目录（底层为 SQLite 文件 `chroma.sqlite3`），可通过 Python 直接查询：

```python
from rag.vector_store import VectorStoreService

vs = VectorStoreService()
retriever = vs.get_retriever()

# 搜索相关知识
docs = retriever.invoke("扫地机器人主刷维护")
for doc in docs:
    print(doc.page_content)
    print("---")
```

查看已加载的文件记录：

```bash
cat data/md5.txt
```

### 会话历史

会话记录存储在 `data/chat_history/chat_history.json`，JSON 格式，可直接查看：

```bash
cat data/chat_history/chat_history.json
```

结构示例：

```json
[
  {
    "id": "981382cf...",
    "title": "我想要购买扫地机器人",
    "created_at": "2026-06-06T14:11:56",
    "updated_at": "2026-06-06T14:15:32",
    "messages": [
      {"role": "user", "content": "..."},
      {"role": "assistant", "content": "..."}
    ]
  }
]
```

### 外部数据

`data/external/records.csv` — 用户使用记录 CSV，每行包含用户ID、特征、效率、耗材、对比、月份。

## 项目架构

```
agent_project/
├── app.py                    # Streamlit 前端界面
├── server.py                 # FastAPI 后端服务器（端口 3000）
├── api.ts                    # 前端 API 调用封装（TypeScript）
│
├── agent/                    # Agent 核心
│   ├── react_agent.py        # ReactAgent 主类，管理工具/中间件/模型
│   └── tools/
│       ├── agent_tools.py    # 内置工具集（RAG检索、用户数据、天气等）
│       ├── middleware.py      # 业务中间件（工具日志、提示词切换）
│       ├── model_monitor.py  # 监控层（token追踪、响应时间、防死循环）
│       └── conversation_summarizer.py  # 记忆层（长对话自动摘要压缩）
│
├── service/                  # 服务层（业务逻辑）
│   ├── chat_service.py       # 聊天服务（会话获取、文件注入、Agent调用、落盘）
│   └── file_upload_service.py  # 文件上传服务（校验、解析、缓存、删除）
│
├── model/
│   └── factory.py            # 模型工厂（ChatTongyi 聊天 + DashScope 嵌入）
│
├── rag/                      # RAG 检索
│   ├── vector_store.py       # ChromaDB 向量库管理（加载、检索）
│   └── rag_service.py        # RAG 摘要服务（检索 + 模型总结）
│
├── utils/                    # 工具模块
│   ├── chat_session_service.py  # 会话管理（CRUD + JSON 持久化）
│   ├── config_handler.py     # YAML 配置加载
│   ├── data_model.py         # 请求/响应 Pydantic 模型
│   ├── prompt_loader.py      # 提示词文件加载
│   ├── bootstrap.py          # 启动自检
│   ├── logger_handler.py     # 日志
│   ├── file_handler.py       # 文件处理（PDF/TXT加载、MD5计算）
│   └── path_tool.py          # 路径工具（相对→绝对）
│
├── config/                   # YAML 配置文件
│   ├── agent.yml             # Agent + 外部数据路径
│   ├── chroma.yml            # 向量库参数（分片、检索k值）
│   ├── rag.yml               # 模型名称
│   └── prompts.yml           # 提示词文件路径
│
├── prompts/                  # 提示词模板
│   ├── main_prompt.txt       # 默认系统提示词
│   ├── report_prompt.txt     # 报告模式提示词
│   └── rag_summarize.txt     # RAG 摘要提示词
│
├── data/                     # 数据目录
│   ├── chat_history/         # 会话历史 JSON
│   ├── external/             # 外部用户数据 CSV
│   └── md5.txt               # 已加载文件哈希记录
│
└── chroma_db/                # ChromaDB 向量库持久化目录
```

### 架构分层

```
┌──────────────────────┐
│   前端层              │  Streamlit (app.py)  /  外部 axios 项目
├──────────────────────┤
│   API 层             │  FastAPI (server.py) — 路由层，只做参数传递
├──────────────────────┤
│   服务层              │  ChatService / FileUploadService — 业务逻辑
├──────────────────────┤
│   Agent 层           │  ReactAgent + 中间件 Pipeline（8个）
│                      │  ┌─────────────────────────┐
│                      │  │ conversation_summarizer  │ ← 记忆压缩
│                      │  │ model_guard              │ ← 死循环检测
│                      │  │ monitor_tool             │ ← 工具日志
│                      │  │ log_before_model         │ ← 模型日志
│                      │  │ report_prompt_switch     │ ← 提示词切换
│                      │  │ tool_guard               │ ← 工具调用防护
│                      │  │ token_collector          │ ← Token 追踪
│                      │  │ monitor_summary          │ ← 结束汇总
│                      │  └─────────────────────────┘
├──────────────────────┤
│   工具层             │  RAG检索 · 用户数据 · 天气 · 报告切换
├──────────────────────┤
│   模型层             │  qwen3-max 聊天  /  text-embedding-v4 嵌入
├──────────────────────┤
│   数据层             │  ChromaDB 向量库  /  CSV 用户数据  /  JSON 会话
└──────────────────────┘
```

### 中间件 Pipeline

中间件按顺序执行，组成一条完整的处理链：

| 顺序 | 中间件 | 类型 | 作用 |
|---|---|---|---|
| 1 | `conversation_summarizer` | `@before_model` | 对话 >30 轮时压缩前 50% 为摘要 |
| 2 | `model_guard` | `@before_model` | 模型调用计数、计时、>20 次抛异常 |
| 3 | `monitor_tool` | `@wrap_tool_call` | 工具调用日志、触发报告模式 |
| 4 | `log_before_model` | `@before_model` | 模型输入前日志 |
| 5 | `report_prompt_switch` | `@dynamic_prompt` | 按 context 切换 main/report 提示词 |
| 6 | `tool_guard` | `@wrap_tool_call` | 连续工具调用 >5 次注入警告 |
| 7 | `token_collector` | `@after_model` | 从响应收集 Token 消耗 |
| 8 | `monitor_summary` | `@after_agent` | Agent 结束输出汇总 |

### 关键设计

**报告模式切换**：不走模型自主判断，由工具 `fill_context_for_report` 触发中间件设置 `context["report"] = True`，然后 `report_prompt_switch` 检测到后切换 system prompt。

**会话持久化**：`ChatSessionService` 管理 `data/chat_history/chat_history.json`，Streamlit 和 FastAPI 共享同一套逻辑和数据。标题自动取第一条用户提问，文件上传消息会截掉注入前缀只保留原始问题。

**知识库去重**：`VectorStoreService.load_documents()` 通过 `data/md5.txt` 记录已加载文件哈希，避免重复写入 ChromaDB。

**上下文压缩**：当对话超过 30 轮，自动将前 50% 压缩为摘要插入上下文，控制 token 消耗和延迟。摘要失败时保留原始消息，不丢上下文。

**文件上传**：`POST /api/files/upload` 接受 txt/pdf，后端校验大小（≤10MB）、解析文本、缓存到内存。发送消息时通过 `fileIds` 引用，内容自动拼入用户消息。`DELETE /api/files/{id}` 支持取消上传时清理缓存。

**监控防护**：`model_guard` 追踪每次模型调用的计数、耗时和 token 消耗；超 20 次抛 RuntimeError 终止。`tool_guard` 检测连续工具调用，超 5 次注入警告而非抛异常，给模型自我纠正机会。

## REST API

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/chat` | 发送消息：`{ message, sessionId?, fileIds? }` → `{ reply, sessionId }` |
| `POST` | `/api/files/upload` | 上传文件（multipart），返回 `{ file: {id, name, size} }` |
| `DELETE` | `/api/files/{id}` | 移除文件缓存 |
| `GET` | `/api/sessions` | 获取会话列表 |
| `GET` | `/api/sessions/{id}` | 获取会话详情 |
| `POST` | `/api/sessions` | 创建会话 |
| `PUT` | `/api/sessions/{id}` | 重命名会话 |
| `DELETE` | `/api/sessions/{id}` | 删除会话 |
