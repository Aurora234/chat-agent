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
from model.factory import chat_model
from utils.prompt_loader import load_system_prompt

from utils.chat_session_service import ChatSessionService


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
            monitor_tool,
            log_before_model,
            report_prompt_switch
        ]
        self.agent = create_agent(
            model=chat_model,
            tools=self.agent_tools,
            middleware=self.middlewares,
            system_prompt=load_system_prompt(),
        )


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
