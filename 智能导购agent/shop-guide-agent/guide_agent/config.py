import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
SILICONFLOW_API_KEY = os.getenv("SILICONFLOW_API_KEY")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PRODUCT_PATH = os.path.join(BASE_DIR, "data", "products.db")
DATA_TEXT_PATH = os.path.join(BASE_DIR, "data", "policy.txt")
STORE_DIRECTORY = os.path.join(BASE_DIR, "data", "datastore")


def create_llm(temperature: float = 0) -> ChatOpenAI:
    """DeepSeek 对话模型：负责闲聊、导购工具决策和生成 SQL。"""
    return ChatOpenAI(
        model="deepseek-chat",
        api_key=DEEPSEEK_API_KEY,
        base_url="https://api.deepseek.com/v1",
        temperature=temperature,
    )


# 硅基流动的 bge-m3：负责语义路由和政策文档的向量化
EMBEDDINGS = OpenAIEmbeddings(
    model="BAAI/bge-m3",
    api_key=SILICONFLOW_API_KEY,
    base_url="https://api.siliconflow.cn/v1",
)
