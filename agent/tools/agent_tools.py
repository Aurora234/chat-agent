import json
import random
from datetime import datetime

import httpx
from langchain_core.tools import tool
from rag.rag_service import RagSummarizeService
from utils.config_handler import agent_config
from utils.path_tool import get_abs_path
from utils.logger_handler import logger

import dotenv
import os
dotenv.load_dotenv()

rag = RagSummarizeService()

user_ids = ["1001", "1002", "1003", "1004", "1005", "1006", "1007", "1008", "1009", "1010"]
month_arr = ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06", "2025-07", "2025-08", "2025-09",
             "2025-10", "2025-11", "2025-12"]

external_data = {}

def _format_record(user_id: str, month: str, record: dict) -> str:
    """把结构化用户记录转成更适合模型消费的纯文本。"""
    parts = [f"用户ID: {user_id}", f"月份: {month}"]
    for key in ("特征", "效率", "耗材", "对比"):
        value = (record.get(key) or "").strip()
        if value:
            parts.append(f"{key}: {value}")
    return "\n".join(parts)

@tool(description="从向量存储中检索参考资料。")
def rag_summarize(query: str) -> str:
    return rag.rag_summarize(query)


@tool
def get_weather(city):
    """
    根据城市名称查询即时天气函数

    :param city: 必要参数，字符串类型，用于表示查询天气的具体城市名称。
                注意，中国的城市需要用对应城市的英文名称代替，例如如果需要查询北京市天气，
                则 city 参数需要输入 'Beijing'。
    :return: OpenWeather API 查询即时天气的结果。具体 URL 请求地址为：
             https://api.openweathermap.org/data/2.5/weather。
             返回结果对象类型为解析之后的 JSON 格式对象，并用字符串形式进行表示，
             其中包含了全部重要的天气信息。
    """
    try:
        # Step 1. 构建请求 URL
        url = "https://api.openweathermap.org/data/2.5/weather"

        # Step 2. 设置查询参数，包括城市名、API Key、单位和语言
        params = {
            "q": f"{city},CN",
            "appid": os.getenv("OPENWEATHER_API_KEY"),  # 从环境变量中读取 API Key
            "units": "metric",  # 使用摄氏度
            "lang": "zh_cn"  # 输出语言为简体中文
        }
        # Step 3. 发送 GET 请求获取天气数据
        response = httpx.get(url, params=params, timeout=10)

        # Step 4. 解析响应内容为 JSON 并序列化为字符串返回
        data = response.json()
        return json.dumps(data)
    except Exception as e:
        logger.error(f"[get_weather]获取天气数据失败：{str(e)}")
        return "获取天气数据失败"


@tool
def get_user_location() -> str:
    """
    获取用户当前位置信息

    :return: 返回用户当前位置信息，格式为字符串。
    """
    return random.choice(["北京", "上海", "广州", "深圳", "杭州"])


@tool
def get_user_id() -> str:
    """
    获取用户ID，格式为字符串
    :return: 返回一个用户ID，格式为字符串。
    """
    return random.choice(user_ids)

@tool
def get_current_month() -> str:
    """
    获取当前月份，格式为字符串
    :return: 返回当前月份，格式为字符串。
    """
    return datetime.now().strftime("%Y-%m")
    # return random.choice(month_arr)


def generate_external_data():
    """
    生成外部数据，并保存到文件中
    {
        "user_id":{
            "month": {"特征": xxx, "效率":xxx, ...}
            "month": {"特征": xxx, "效率":xxx, ...}
            ...
        }
        ...
    }
    """
    if not external_data:
        external_data_path = get_abs_path(agent_config["external_data_path"])
        if not os.path.exists(external_data_path):
            raise FileNotFoundError(f"[generate_external_data]外部数据文件{external_data_path}不存在")
        with open(external_data_path, "r", encoding="utf-8") as f:
            for line in f.readlines()[1:]:
                arr: list[str] = line.strip().split(",")
                user_id: str = arr[0].replace('"', "")
                if not user_id: # 如果没有用户ID，这表明这条数据是无效数据
                    continue
                feature: str = arr[1].replace('"', "")
                efficiency: str = arr[2].replace('"', "")
                consumables: str = arr[3].replace('"', "")
                comparison: str = arr[4].replace('"', "")
                time: str = arr[5].replace('"', "")
                if user_id not in external_data:
                    external_data[user_id] = {}
                external_data[user_id][time] = {
                    "特征": feature,
                    "效率": efficiency,
                    "耗材":consumables,
                    "对比": comparison,
                }

@tool
def fetch_external_data_by_month(user_id: str, month: str) -> str:
    """
    从外部系统中获取指定用户在指定月份的使用记录，以纯字符串形式返回，若未检索到结果则返回空字符串。
    :param user_id 用户id:
    :param month 指定月份，格式为year-month，例如2025-01:
    :return:
    """
    generate_external_data()
    try:
        return external_data[user_id][month]
    except KeyError:
        logger.warning(f"[fetch_external_data_by_month]用户{user_id}在{month}内没有使用数据")
        return ""

@tool
def fetch_external_data_by_year(user_id: str, year: str) -> str:
    """
    从外部系统中获取指定用户在某一年的的使用记录，以纯字符串形式返回，若未检索到结果则返回空字符串。
    :param user_id 用户id:
    :param year 指定年份，格式为字符串，例如2025:
    :return: 返回结果为字典格式：key是月份，value是当月的使用记录。
    """
    generate_external_data()
    try:
        return external_data[user_id]
    except KeyError:
        logger.warning(f"[fetch_external_data_by_year]用户{user_id}在{year}内没有使用数据")
        return ""


@tool(description="无入参，无返回值，调用后出发中间件，自动为报告生成场景动态注入上下文信息，为后续提示词切换提供上下文信息。")
def fill_context_for_report():
    logger.info("[fill_context_for_report]已调用，触发中间件report_prompt_switch。")
    return ""

@tool(description="列出指定用户有哪些可查询的报告月份。")
def list_report_months(user_id: str):
    """返回某个用户有哪些可查询的月份。"""
    generate_external_data()
    months = sorted(external_data.get(user_id, {}).keys())
    if not months:
        return f"未找到用户 {user_id} 的可用报告月份。"
    return f"用户 {user_id} 可查询月份：{', '.join(months)}"

@tool(description="获取指定用户最近一个月的使用记录。")
def fetch_latest_external_data(user_id: str):
    """返回某个用户最新一期记录。"""
    generate_external_data()
    if user_id not in external_data:
        return f"未找到用户 {user_id} 的使用数据。"

    latest_month = sorted(external_data[user_id].keys())[-1]
    return _format_record(user_id, latest_month, external_data[user_id][latest_month])


if __name__ == '__main__':
    # print(fetch_external_data("1001", "2025-01"))
    print(get_weather("Beijing"))

