from langchain.agents import create_agent

from agent.tools.agent_tools import (
    get_user_id,
    get_user_location,
    get_current_month,
    fetch_external_data_by_month,
    fetch_external_data_by_year,
    rag_summarize,
    fill_context_for_report,
    get_weather,
    list_report_months,
    fetch_latest_external_data
)
from agent.tools.middleware import monitor_tool, log_before_model, report_prompt_switch
from agent.tools.model_monitor import model_guard, token_collector, tool_guard, monitor_summary
from agent.tools.conversation_summarizer import conversation_summarizer
from model.factory import chat_model
from utils.prompt_loader import load_system_prompt



class ReactAgent:
    def __init__(self):
        self.agent_tools = [
            get_user_id,
            get_user_location,
            get_current_month,
            fetch_external_data_by_month,
            fetch_external_data_by_year,
            rag_summarize,
            fill_context_for_report,
            get_weather,
            list_report_months,
            fetch_latest_external_data
        ]
        self.middlewares = [
            conversation_summarizer,  # 记忆层：对话超 30 轮时压缩前 50% 为摘要
            model_guard,        # 监控层：模型调用前计数/计时/防死循环
            monitor_tool,
            log_before_model,
            report_prompt_switch,
            tool_guard,         # 监控层：工具调用前计数/防连续工具死循环
            token_collector,    # 监控层：模型调用后收集 token 消耗
            monitor_summary,    # 监控层：agent 执行完毕汇总日志
        ]
        self.agent = create_agent(
            model=chat_model,
            tools=self.agent_tools,
            middleware=self.middlewares,
            system_prompt=load_system_prompt(),
        )


    def execute(self, prompt):
        """
        非流式执行，直接返回最终 AI 回复文本。
        :param prompt: {"messages": [...]}
        :return: str — 最后一条 AI 消息的文本内容
        """
        result = self.agent.invoke(input=prompt, context={"report": False})
        messages = result.get('messages', [])
        # 从后往前找最后一条有内容的 AI 消息
        for msg in reversed(messages):
            if getattr(msg, 'type', '') == 'ai' and msg.content:
                return msg.content.strip()
        return ""

    def execute_stream(self, prompt):
        """
        执行流式执行
        :param query:
        :return:
        """
        # input = {
        #     "messages": [
        #         {"role": "user", "content": query}
        #     ]
        # }
        for chunk in self.agent.stream(input=prompt, stream_mode="values", context={"report": False}):
            latest_message = chunk['messages'][-1]
            # 只输出 assistant 的回复，过滤掉 user / tool 消息
            msg_type = getattr(latest_message, 'type', '')
            if latest_message and msg_type == 'ai' and latest_message.content:
                yield latest_message.content.strip() + "\n"


if __name__ == '__main__':
    agent = ReactAgent()

    for chunk in agent.execute_stream("生成我的当前月份使用报告。"):
        print(chunk, end="", flush=True)
