import os.path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from utils.config_handler import chroma_config
from model.factory import embedding_model
from langchain_text_splitters import RecursiveCharacterTextSplitter

from utils.logger_handler import logger
from utils.path_tool import get_abs_path
from utils.file_handler import pdf_loader, txt_loader, listdir_with_allowed_type, get_file_md5_hex


class VectorStoreService:
    def __init__(self):
        self.vector_store = Chroma(
            persist_directory=get_abs_path(chroma_config["persist_directory"]),
            embedding_function=embedding_model,
            collection_name=chroma_config["collection_name"],
        )

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chroma_config["chunk_size"],
            chunk_overlap=chroma_config["chunk_overlap"],
            separators=chroma_config["separators"],
            length_function=len,
        )

    def get_retriever(self):
        return self.vector_store.as_retriever(search_kwargs={"k": chroma_config["k"]})

    def load_documents(self):
        """
        从文件内读取数据文件，转为向量存入向量库
        压计算文件的md5做去重
        :param self:
        :param filepaths:
        :return:
        """

        def check_md5_hex(md5_hex: str):
            if not os.path.exists(get_abs_path(chroma_config["md5_hex_store"])):
                # 创建文件
                open(get_abs_path(chroma_config["md5_hex_store"]), "w", encoding="utf-8")
                return False
            with open(get_abs_path(chroma_config["md5_hex_store"]), "r", encoding="utf-8") as f:
                for line in f.readlines():
                    line = line.strip()
                    if line == md5_hex:
                        return True
                return False

        def save_md5_hex(md5_hex: str):
            with open(get_abs_path(chroma_config["md5_hex_store"]), "a", encoding="utf-8") as f:
                f.write(md5_hex + "\n")

        def get_file_documents(filepath: str) -> list[Document]:
            if filepath.endswith("pdf"):
                return pdf_loader(filepath)
            elif filepath.endswith("txt"):
                return txt_loader(filepath)
            else:
                return []

        allowed_files_path = listdir_with_allowed_type(
            get_abs_path(chroma_config["data_path"]),
            tuple(chroma_config["allow_knowledge_file_type"]))
        for filepath in allowed_files_path:
            md5_hex = get_file_md5_hex(filepath)
            if check_md5_hex(md5_hex):
                logger.info(f"[加载知识库]文件{filepath}已存在于向量库内。")
                continue
            try:
                documents = get_file_documents(filepath)
                if not documents:
                    logger.warning(f"[加载知识库]文件{filepath}内无有效文本，跳过。")
                    continue

                texts = self.splitter.split_documents(documents)
                if not texts:
                    logger.warning(f"[加载知识库]文件{filepath}分片后无有效文本，跳过。")
                    continue
                # 存入向量库，并记录md5值，避免重复处理
                self.vector_store.add_documents(texts)
                save_md5_hex(md5_hex)

            except Exception as e:
                # exc_info=True 会记录详细的报错信息，否则仅记录报错信息本身
                logger.error(f"[加载知识库]文件{filepath}加载失败：{str(e)}", exc_info=True)


if __name__ == "__main__":
    vector_store_service = VectorStoreService()
    vector_store_service.load_documents()

    retriever = vector_store_service.get_retriever()

    res = retriever.invoke("干湿分离")
    for r in res:
        print(r)
        print("-"*20)

