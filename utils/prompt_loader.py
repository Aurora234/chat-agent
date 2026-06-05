from utils.config_handler import prompts_config
from utils.path_tool import get_abs_path
from utils.logger_handler import logger



def load_system_prompt():
    try:
        abs_path = get_abs_path(prompts_config["main_prompt_path"])
    except Exception as e:
        logger.error(f"[load_system_prompt] 在yaml中未找到main_prompt_path字段")
        raise e

    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"[load_system_prompt] 读取系统提示词失败：{str(e)}")
        raise e


def load_rag_prompt():
    try:
        abs_path = get_abs_path(prompts_config["rag_summarize_prompt_path"])
    except Exception as e:
        logger.error(f"[load_rag_summarize] 在yaml中未找到rag_summarize_prompt_path字段")
        raise e

    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"[load_rag_summarize] 读取rag_summarize提示词失败：{str(e)}")
        raise e


def load_report_prompt():
    try:
        abs_path = get_abs_path(prompts_config["report_prompt_path"])
    except Exception as e:
        logger.error(f"[load_report_prompt] 在yaml中未找到report_prompt_path字段")
        raise e

    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"[load_report_prompt] 读取report_prompt提示词失败：{str(e)}")
        raise e

if __name__ == "__main__":
    print("系统提示词")
    print(load_system_prompt())
    print("rag提示词")
    print(load_rag_prompt())
    print("report提示词")
    print(load_report_prompt())

