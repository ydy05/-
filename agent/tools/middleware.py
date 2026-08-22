from typing import Callable
from langchain.agents.middleware import AgentState, ModelRequest, Runtime, before_model, dynamic_prompt, wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain.tools.tool_node import ToolCallRequest
from langgraph.types import Command
from utils.logger_handler import logger
from utils.prompt_loader import load_report_prompts,load_system_prompts


@wrap_tool_call
def monitor_tool(
        #请求的数据封装
        request: ToolCallRequest,
        #执行的函数本身
        handler: Callable[[ToolCallRequest], ToolMessage | Command]
) -> ToolMessage:         #工具执行的监控
    logger.info(f"[tool monitor]执行工具：{request.tool_call['name']}")
    tool_args = request.tool_call.get("args") or {}
    logger.info(f"[tool monitor]传入参数字段：{sorted(tool_args)}")
        
    try:
        result = handler(request)
        logger.info(f"[tool monitor]工具：{request.tool_call['name']}调用成功")
        if request.tool_call['name'] == 'fill_context_for_report':
            request.runtime.context["report"] = True

        return result
    except Exception as e:
        logger.error(f"[tool monitor]工具：{request.tool_call['name']}调用失败，原因：{str(e)}")
        raise e


@before_model
def log_before_model(
    state: AgentState,      #整个智能体中的状态记录
    runtime: Runtime        #记录了整个执行过程中的上下文信息
):     #在模型执行前输出日志
    logger.info(f"[log_before_model]即将调用模型，带有{len(state['messages'])}条消息")
    latest_message = state['messages'][-1]
    logger.debug(
        "[log_before_model]%s | content_length=%s",
        type(latest_message).__name__,
        len(str(latest_message.content)),
    )

    return None



@dynamic_prompt             #每一次在生成提示词之前调用此函数
def report_prompt_switch(request: ModelRequest): #动态切换提示词
    is_report = request.runtime.context.get("report", False)
    if is_report:       #是报告生成场景，返回报告生成提示词
        return load_report_prompts()

    return load_system_prompts()

