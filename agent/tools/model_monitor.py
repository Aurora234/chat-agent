"""
监控层中间件 —— 拦截模型调用和工具调用，实时追踪 token 消耗、响应时间，防止死循环。

中间件执行时序：
    before_model → [模型调用] → after_model → [工具调用（如有）] → 循环
    before_agent → [上述循环] → after_agent（全部结束）
"""

import time
from typing import Any, Callable

from langchain.agents.middleware import before_model, after_model, after_agent, wrap_tool_call
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command

from utils.logger_handler import logger

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------

MAX_MODEL_CALLS = 20          # 单次请求最多调用模型的次数
MAX_CONSECUTIVE_TOOLS = 5     # 连续工具调用的上限（不需工具时不触发）

# runtime.context 中的存储键
_MONITOR_KEY = "__model_monitor__"

# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------


def _init_ctx(runtime: Any) -> dict:
    """初始化或获取监控上下文。"""
    if _MONITOR_KEY not in runtime.context:
        runtime.context[_MONITOR_KEY] = {
            "model_calls": 0,
            "tool_calls": 0,
            "consecutive_tools": 0,
            "start_time": time.time(),
            "last_model_time": None,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
        }
    return runtime.context[_MONITOR_KEY]

# ---------------------------------------------------------------------------
# 1. 模型调用前 —— 计数、计时、防死循环
# ---------------------------------------------------------------------------


@before_model
def model_guard(state: dict, runtime: Any) -> None:
    """
    每次模型调用前触发。
    - 递增调用计数，检测是否超过上限
    - 记录距上次调用的间隔时间
    - 打印当前状态的摘要日志
    """
    ctx = _init_ctx(runtime)
    ctx["model_calls"] += 1

    # —— 死循环硬终止 ——
    if ctx["model_calls"] > MAX_MODEL_CALLS:
        raise RuntimeError(
            f"[model_guard] 模型调用次数已达上限 {MAX_MODEL_CALLS}，疑似死循环，强制终止。"
        )

    now = time.time()
    elapsed_total = now - ctx["start_time"]
    last_interval = now - ctx["last_model_time"] if ctx["last_model_time"] else 0
    ctx["last_model_time"] = now

    messages = state.get("messages", [])
    msg_count = len(messages)

    # 统计消息类型分布
    type_counts = {"human": 0, "ai": 0, "tool": 0}
    for m in messages:
        t = getattr(m, "type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1

    logger.info(
        f"[model_guard] 第 {ctx['model_calls']}/{MAX_MODEL_CALLS} 次模型调用 | "
        f"消息总数: {msg_count} (human:{type_counts.get('human',0)} ai:{type_counts.get('ai',0)} tool:{type_counts.get('tool',0)}) | "
        f"累计耗时: {elapsed_total:.1f}s | "
        f"距上次模型调用: {last_interval:.1f}s | "
        f"累计Token: 入{ctx['total_input_tokens']}/出{ctx['total_output_tokens']} | "
        f"连续工具调用: {ctx['consecutive_tools']}"
    )

    return None

# ---------------------------------------------------------------------------
# 2. 模型调用后 —— 收集 token 消耗
# ---------------------------------------------------------------------------


@after_model
def token_collector(state: dict, runtime: Any) -> None:
    """
    每次模型调用后触发。
    从最新一条 AIMessage 的 response_metadata 中提取 token_usage 并累加。
    模型成功响应后，重置连续工具调用计数器。
    """
    ctx = runtime.context.get(_MONITOR_KEY)
    if not ctx:
        return

    messages = state.get("messages", [])
    if not messages:
        return

    last_msg = messages[-1]
    if not isinstance(last_msg, AIMessage):
        return

    # 提取 token 消耗
    metadata = getattr(last_msg, "response_metadata", None) or {}
    usage = metadata.get("token_usage", {})
    if usage:
        input_tokens = usage.get("input_tokens", 0) or usage.get("prompt_tokens", 0)
        output_tokens = usage.get("output_tokens", 0) or usage.get("completion_tokens", 0)
        ctx["total_input_tokens"] += input_tokens
        ctx["total_output_tokens"] += output_tokens
        logger.info(
            f"[token_collector] 本轮消耗: 入{input_tokens}/出{output_tokens} | "
            f"累计: 入{ctx['total_input_tokens']}/出{ctx['total_output_tokens']}"
        )

    # 模型给出了文本回复（非 tool_calls），说明本轮不需要继续调用工具，重置计数
    if last_msg.content and not getattr(last_msg, "tool_calls", None):
        ctx["consecutive_tools"] = 0

    return None

# ---------------------------------------------------------------------------
# 3. 工具调用前 —— 计数、防连续工具死循环
# ---------------------------------------------------------------------------


@wrap_tool_call()
def tool_guard(request: ToolCallRequest, handler: Callable) -> ToolMessage | Command:
    """
    每次工具调用前触发。
    - 递增工具调用计数
    - 检测连续工具调用是否超限
    - 超限时注入警告消息（不抛异常，给模型自我纠正的机会）
    """
    ctx = _init_ctx(request.runtime)
    ctx["tool_calls"] += 1
    ctx["consecutive_tools"] += 1

    tool_name = request.tool_call.get("name", "unknown")
    args = request.tool_call.get("args", {})

    logger.info(
        f"[tool_guard] 工具: {tool_name} | "
        f"参数: {str(args)[:120]} | "
        f"连续工具: {ctx['consecutive_tools']}/{MAX_CONSECUTIVE_TOOLS}"
    )

    # 超限时拦截，返回警告消息让模型停止调工具
    if ctx["consecutive_tools"] > MAX_CONSECUTIVE_TOOLS:
        logger.warning(f"[tool_guard] 连续工具调用超限！拦截 {tool_name}，提示模型生成最终回复。")
        return ToolMessage(
            content=(
                f"⛔ 你已连续调用了 {ctx['consecutive_tools']} 次工具（上限 {MAX_CONSECUTIVE_TOOLS}）。"
                f"请立刻基于已有信息生成最终回复，不要再调用任何工具。"
            ),
            tool_call_id=request.tool_call.get("id", tool_name),
        )

    return handler(request)

# ---------------------------------------------------------------------------
# 4. Agent 全部执行完毕 —— 汇总日志
# ---------------------------------------------------------------------------


@after_agent
def monitor_summary(state: dict, runtime: Any) -> None:
    """Agent 执行完毕后输出汇总监控信息。"""
    ctx = runtime.context.get(_MONITOR_KEY)
    if not ctx:
        return

    elapsed = time.time() - ctx["start_time"]
    logger.info(
        f"[monitor_summary] ======== 监控汇总 ========"
    )
    logger.info(
        f"[monitor_summary] 监控时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ctx['start_time']))} | "
        f"[monitor_summary] 总耗时: {elapsed:.1f}s | "
        f"模型调用: {ctx['model_calls']}次 | "
        f"工具调用: {ctx['tool_calls']}次 | "
        f"输入Token: {ctx['total_input_tokens']} | "
        f"输出Token: {ctx['total_output_tokens']} | "
        f"总Token: {ctx['total_input_tokens'] + ctx['total_output_tokens']}"
    )
    logger.info(
        f"[monitor_summary] ================================"
    )

    return None
