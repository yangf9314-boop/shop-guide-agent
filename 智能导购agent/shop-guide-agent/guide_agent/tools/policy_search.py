import os
from typing import List

from langchain.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from guide_agent.config import EMBEDDINGS, DATA_TEXT_PATH, STORE_DIRECTORY


class VectorStoreManager:
    """管理政策文档的向量索引：有索引直接加载，没有则切分文档并构建。"""

    def __init__(self, data_path: str, store_directory: str, embeddings):
        self.data_path = data_path
        self.store_directory = store_directory
        self.embeddings = embeddings
        self.vectorstore = self.load_or_create_vectorstore()

    def load_vectorstore(self):
        return FAISS.load_local(
            self.store_directory,
            self.embeddings,
            allow_dangerous_deserialization=True
        )

    def create_vectorstore(self):
        loader = TextLoader(self.data_path, encoding='utf8')
        documents = loader.load()
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        document_chunks = text_splitter.split_documents(documents)

        vectorstore = FAISS.from_documents(document_chunks, self.embeddings)
        vectorstore.save_local(self.store_directory)
        return vectorstore

    def check_existing_vectorstore(self):
        return os.path.exists(os.path.join(self.store_directory, "index.faiss"))

    def load_or_create_vectorstore(self):
        if self.check_existing_vectorstore():
            return self.load_vectorstore()
        else:
            return self.create_vectorstore()

    @staticmethod
    def create(data_path: str, store_directory: str, embeddings):
        return VectorStoreManager(data_path, store_directory, embeddings)


@tool
def policy_search_tool(query: str) -> List[str]:
    """检索店铺政策文档。顾客询问退换货、配送、运费、发票、保修、会员权益等店铺规则时使用。

    Args:
        query (str): 政策相关的查询问题，例如"退货流程是什么"。

    Returns:
        List[str]: 最相关的政策原文片段列表。
    """
    vector_store_manager = VectorStoreManager.create(
        DATA_TEXT_PATH,
        STORE_DIRECTORY,
        EMBEDDINGS
    )

    results = vector_store_manager.vectorstore.similarity_search(query, k=5)
    return [doc.page_content for doc in results]
