from typing import TypedDict

from langchain_core.tools import tool
from langchain.tools import ToolRuntime
from agent.tools.external_api import ExternalAPIClient, ExternalAPIError
from utils.config_handler import agent_config
import os
import csv
from utils.path_tool import get_abs_path
from utils.logger_handler import logger


class AgentContext(TypedDict, total=False):
    """一次 Agent 请求中由应用注入、且不会暴露给模型的上下文。"""

    report: bool
    client_ip: str
    timezone: str



external_data = {}
rag = None
external_api = ExternalAPIClient(agent_config.get("api", {}), logger=logger)
FIXED_USER_ID = str(agent_config.get("fixed_user_id", "1001"))


def get_rag_service():
    """延迟初始化 RAG，避免测试普通 API 工具时加载向量库。"""
    global rag
    if rag is None:
        from rag.rag_service import RagSummarizeService

        rag = RagSummarizeService()
    return rag


@tool(description="从向量存储中检索参考资料")
def rag_summarize(query: str) -> str:
    return get_rag_service().rag_summarize(query)

@tool(description="获取指定城市天气，以字符串形式返回")
def get_weather(city: str) -> str:
    try:
        return external_api.get_weather(city)
    except ExternalAPIError as exc:
        logger.warning("[get_weather] 获取%s天气失败：%s", city, exc)
        return f"无法获取{city}的天气：{exc}"

@tool(description="通过IP定位API近似获取用户所在城市，以字符串形式返回")
def get_user_location(runtime: ToolRuntime[AgentContext]) -> str:
    client_ip = runtime.context.get("client_ip")
    try:
        return external_api.get_user_location(client_ip)
    except ExternalAPIError as exc:
        logger.warning("[get_user_location] 获取用户城市失败：%s", exc)
        return f"无法获取用户所在城市：{exc}"

@tool(description="获取演示用户的固定id，以字符串形式返回")
def get_user_id() -> str :
    return FIXED_USER_ID

@tool(description="通过时间API获取当前月份，以YYYY-MM字符串形式返回")
def get_current_month(runtime: ToolRuntime[AgentContext]) -> str:
    timezone_name = runtime.context.get(
        "timezone", agent_config.get("api", {}).get("timezone", "Asia/Shanghai")
    )
    return external_api.get_current_month(timezone_name)

def generate_external_data():
    """
    {
        "user_id1":{
            "month1":{"特征": xxx, "效率": xxx, ...},
            "month2":{"特征": xxx, "效率": xxx, ...},
            "month3":{"特征": xxx, "效率": xxx, ...},
            "month4":{"特征": xxx, "效率": xxx, ...},
            ...
        },

        "user_id2":{
        "month1":{"特征": xxx, "效率": xxx, ...},
        "month2":{"特征": xxx, "效率": xxx, ...},
        "month3":{"特征": xxx, "效率": xxx, ...},
        "month4":{"特征": xxx, "效率": xxx, ...},
        ...
            },
        ...
    }
    """
    if not external_data:
        external_data_path = get_abs_path(agent_config['external_data_path'])
        if not os.path.exists(external_data_path):
            raise FileNotFoundError(f"外部文件{external_data_path}不存在")


        with open(external_data_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)

            next(reader, None)   # 跳过第一行表头

            for arr in reader:
                user_id:str = arr[0]
                feature:str = arr[1]
                efficiency:str = arr[2]
                consumables:str = arr[3]
                comparison:str = arr[4]
                time:str = arr[5]

                if user_id not in external_data:
                    external_data[user_id] ={}

                external_data[user_id][time] = {
                    "特征": feature,
                    "效率": efficiency,
                    "耗材": consumables,
                    "对比": comparison
                }


        


@tool(description="从外部系统中获取指定用户用户在指定月份的使用记录，以字符串形式返回，如果为检索到返回空字符串")
def fetch_external_data(user_id: str, month: str) ->str:
    generate_external_data()

    try:
        return external_data[user_id][month]
    except KeyError:
        logger.warning(f"[fetch_external_data]未能检索到指定用户在{month}的使用记录")
        return ""







@tool(description="无入参，无返回值，调用后出发中间件自动为报告生成的场景动态注入上下文信息，为后续提示词切换提供上下文信息")
def fill_context_for_report():
    return "fill_context_for_report已调用"
