import hashlib
import os
from utils.logger_handler import logger
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader, TextLoader

def get_file_md5_hex(filepath: str):
    """
    获取文件md5 十六进制字符串
    :param filepath:
    :return:
    """
    if not os.path.exists(filepath):
        logger.error(f"[get_file_md5_hex]文件不存在：{filepath}")
        return
    if not os.path.isfile(filepath):
        logger.error(f"[get_file_md5_hex]路径{filepath}不是文件")
        return
    md5_obj = hashlib.md5()

    chunk_size = 4 * 1024 # 4kb分片
    try:
        with open( filepath, "rb") as f:  # 二进制读取
            while chunk := f.read(chunk_size):
                md5_obj.update(chunk)
            md5_hex = md5_obj.hexdigest()
            return md5_hex
    except Exception as e:
        logger.error(f"[get_file_md5_hex]文件读取错误：{e}")
        return None


    pass

def listdir_with_allowed_type(path: str, allowed_types: tuple[str]):
    """
    返回文件夹内的文件列表（允许的文件后缀allowed_types）
    :param path:
    :param allowed_types:
    :return:
    """

    files = []
    if not os.path.isdir(path):
        logger.error(f"[listdir_with_allowed_type]路径{path}不是文件夹")
        return tuple(files)
    for f in os.listdir(path):
        if f.endswith(allowed_types):
            files.append(os.path.join(path, f))
    return tuple(files)


def pdf_loader(filepath: str, password: str = None) -> list[Document]:
    return PyPDFLoader(filepath, password).load()


def txt_loader(filepath: str) -> list[Document]:
    return TextLoader(filepath,encoding="utf-8").load()

if __name__ == "__main__":
    print(listdir_with_allowed_type("data", ("pdf", "txt")))

