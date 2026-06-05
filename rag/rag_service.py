"""
总结服务类：用户提问，搜索参考资料，将提问和参考资料提交给模型，让模型总结回复
"""
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from rag.vector_store import VectorStoreService
from utils.prompt_loader import load_rag_prompt
from model.factory import chat_model





class RagSummarizeService(object):
    """
    RAG服务，可以进行问题检索，或ai总结的rag服务
    """

    def __init__(self):
        self.vector_store = VectorStoreService()
        self.retriever = self.vector_store.get_retriever()
        self.prompt_text = load_rag_prompt()
        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", self.prompt_text),
                ("human", "{input}"),
            ]
        )
        self.model = chat_model
        self.chain = self._init_chain()

    def _init_chain(self):
        chain = self.prompt_template | self.model | StrOutputParser()
        return chain

    def _print_prompt(prompt):
        print("-" * 20)
        print(prompt.to_string())
        print("-" * 20)
        return prompt

    def retriever_docs(self, query) -> list[Document]:
        docs = self.retriever.invoke(query)
        return docs

    def rag_summarize(self, query) -> str:
        reference_docs = self.retriever_docs(query)

        reference = ""
        count = 0
        for doc in reference_docs:
            count += 1
            reference += f"参考资料{count}：参考资料：{doc.page_content} | 元数据{doc.metadata}\n"
        if not reference:
            reference = "没有参考资料"
        return self.chain.invoke(input={"input": query, "reference": reference})


if __name__ == "__main__":
    rag_summarize_service = RagSummarizeService()
    print(rag_summarize_service.rag_summarize("扫地机器人主刷维护建议？"))
