import sqlite3
from typing import Union, List, Dict

from langchain.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain.tools import tool

from guide_agent.config import create_llm, DATA_PRODUCT_PATH

PRODUCT_RECOMMENDATION_PROMPT = """
你是一个 SQL 专家。请根据用户的问题，生成一条 SQLite 查询语句，用于检索商品信息或推荐商品。

数据库表 products 的字段如下：
- product_code: 商品编号（TEXT）
- product_name: 商品名称（TEXT）
- material: 材质（TEXT）
- size: 可选尺码（TEXT，例如 "S, M, L"）
- color: 颜色（TEXT，可能包含多个颜色）
- brand: 品牌（TEXT）
- gender: 适用人群（TEXT，男 / 女 / 中性）
- stock_quantity: 库存数量（INTEGER）
- price: 价格，单位为人民币元（REAL）

要求：
1. 商品名称、颜色、材质等文本匹配使用 LIKE 模糊查询，例如用户说"裙子"应能匹配各种裙装，说"红色"应匹配 color 中包含红色的商品。
2. 价格、库存等条件使用数值比较；用户说"200元以内"即 price <= 200。
3. 有货指 stock_quantity > 0，推荐类问题默认只查有货商品。
4. 只生成一条 SELECT 查询，不要生成其他任何类型的语句。
5. 只输出 SQL 语句本身，不要输出解释、注释或 markdown 代码块标记。
6. 不要过度约束：材质、款式等描述存在同义差异（如用户说"加绒"，库里可能记作"抓绒"），这类词不要放进 WHERE 条件；优先用商品名称关键词、价格和库存条件，宁可多返回几条。
7. 优先保证能查到候选商品，查得宽一点比查不到更有用。

用户问题：{input}
"""


class ProductDataLoader:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def connect(self):
        self.conn = sqlite3.connect(self.db_path)

    def close(self):
        if self.conn:
            self.conn.close()

    @staticmethod
    def clean_sql_query(query: str) -> str:
        return query.replace('```sql', '').replace('```', '').strip()

    def execute_query(self, query: str, params: tuple = ()) -> List[Dict]:
        if not self.conn:
            self.connect()
        cleaned_query = self.clean_sql_query(query)
        # 只允许只读查询，防止大模型生成写操作语句
        if not cleaned_query.lower().startswith("select"):
            raise ValueError("仅允许 SELECT 只读查询")
        cursor = self.conn.cursor()
        cursor.execute(cleaned_query, params)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


@tool
def product_search_tool(input: str) -> Union[List[Dict], str]:
    """检索商品信息。查询商品的价格、库存、尺码、颜色、材质，或根据顾客需求推荐商品时使用。

    Args:
        input (str): 自然语言描述的商品查询需求，例如"200元以内的红色连衣裙"。

    Returns:
        Union[List[Dict], str]: 商品字典列表，或错误信息。
    """
    try:
        llm = create_llm()
        prompt = PromptTemplate(
            template=PRODUCT_RECOMMENDATION_PROMPT,
            input_variables=["input"]
        )

        with ProductDataLoader(DATA_PRODUCT_PATH) as product_data_loader:
            chain = (
                {"input": RunnablePassthrough()}
                | prompt
                | llm
                | (lambda x: product_data_loader.execute_query(x.content))
            )
            result = chain.invoke(input)

        return result
    except Exception as e:
        return f"商品检索出错: {str(e)}"
