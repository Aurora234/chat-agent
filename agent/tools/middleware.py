from typing import Callable

from langchain.agents.middleware import wrap_tool_call, before_model, dynamic_prompt, ModelRequest
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from utils.logger_handler import logger
from utils.prompt_loader import load_report_prompt, load_system_prompt


@wrap_tool_call()
def monitor_tool(request: ToolCallRequest,
                 handler: Callable[[ToolCallRequest], ToolMessage | Command]) -> ToolMessage | Command:
    """统一记录工具调用日志，并在必要时修改 runtime context。"""
    logger.info(f"[monitor_tool]中间件 工具调用时：调用工具{request.tool_call['name']} | 传入参数{request.tool_call['args']}")

    try:
        result = handler(request)
        logger.info(f"[monitor_tool]工具{request.tool_call['name']}执行成功")
        # 报告模式不靠模型自己记忆，而是由专门工具显式打开上下文开关。
        if request.tool_call["name"] == "fill_context_for_report":
            request.runtime.context["report"] = True

        return result
    except Exception as e:
        logger.error(f"[monitor_tool]工具{request.tool_call['name']}执行失败：{str(e)}")
        return ToolMessage(
            content=f"工具{request.tool_call['name']}调用失败：{str(e)}",
            tool_call_id=request.tool_call.get("id", request.tool_call['name']),
        )

@before_model
def log_before_model(state, runtime):
    logger.info(f"[log_before_model]中间件 模型输入前，即将调用模型，带有个{len(state['messages'])}条消息，")
    # print({state['messages'][-1].content})
    logger.debug(f"[log_before_model]消息内容：{type(state['messages'][-1])} | {state['messages'][-1].content}")

    return None

@dynamic_prompt
def report_prompt_switch(request:ModelRequest):
    """
    每一次在生成提示词之前，调用此函数，自动切换系统提示词。
    :return:
    """
    print(request.runtime)
    is_report = request.runtime.context.get("report", False)

    if is_report:
        logger.info("[report_prompt_switch]中间件触发切换提示词：report_prompt。")
        return load_report_prompt()
    else:
        logger.info("[report_prompt_switch]中间件触发切换提示词：main_prompt。")
        return load_system_prompt()




