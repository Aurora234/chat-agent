import logging
import os

from utils.path_tool import get_abs_path
from datetime import datetime

# 日志保存的根目录
date = datetime.now().strftime("%Y-%m-%d")
LOG_ROOT = os.path.join(get_abs_path("logs"), date)

# 创建日志目录，如果不存在
os.makedirs(LOG_ROOT, exist_ok=True)

# 日志格式
DEFAULT_LOG_FORMAT = logging.Formatter(
    fmt="%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

def get_logger(
        name: str = "agent",
        console_level:int = logging.INFO,
        file_level: int = logging.DEBUG,
        log_file: str = None,
)-> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # 避免重复添加Handler
    if logger.handlers:
        return logger

    # 控制台Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)  # 控制台日志级别，大于等于级别的日志才会输出
    console_handler.setFormatter(DEFAULT_LOG_FORMAT)
    logger.addHandler(console_handler)

    #  文件Handler
    # logger启动时创建一个日志文件
    if not log_file:
        log_file = os.path.join(
            LOG_ROOT,
            f"{name}_{datetime.now().strftime('%H%M')}.log",
        )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(file_level)  # 文件日志级别，大于等于级别的日志才会输出
    file_handler.setFormatter(DEFAULT_LOG_FORMAT)
    logger.addHandler(file_handler)

    logger.info("logger 启动了")

    return logger

logger = get_logger()

if __name__ == "__main__":
    logger.info("一般信息日志")
    logger.error("错误")
    logger.warning("警告")
    logger.debug("调试")
