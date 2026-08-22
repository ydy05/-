from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from model.factory import chat_model, embedding_model
from utils.prompt_loader import load_system_prompts
from agent.tools.agent_tools import (AgentContext,rag_summarize,get_weather,get_user_id,
                               get_user_location,get_current_month,fill_context_for_report,
                               fetch_external_data)
from agent.tools.middleware import monitor_tool,report_prompt_switch,log_before_model



class ReactAgent():
    def __init__(self):
        self.agent = create_agent(
            model=chat_model,
            system_prompt=load_system_prompts(),
            tools=[rag_summarize,get_current_month,get_user_location,get_user_id,
                   get_weather,fetch_external_data,fill_context_for_report],
            middleware=[monitor_tool,log_before_model,report_prompt_switch],
            context_schema=AgentContext,
        )

    def execute_stream(self, query: str, context: AgentContext | None = None):
        input_dict = {
            "messages": [
                {"role": "user", "content": query}
            ]
        }
        #第三个参数context就是上下文runtime中的信息，就是我们做提示词要切换的信息

        runtime_context: AgentContext = dict(context or {})
        runtime_context["report"] = False

        for chunk in self.agent.stream(
            input_dict, stream_mode="values", context=runtime_context
        ):
            latest_msg = chunk['messages'][-1]
            text = str(latest_msg.text).strip() if isinstance(latest_msg, AIMessage) else ""
            if text:
                yield text + "\n"




if __name__ == "__main__":
    agent = ReactAgent()
    for chunk in agent.execute_stream("生成我的使用报告"):
        print(chunk, end='', flush=True)
