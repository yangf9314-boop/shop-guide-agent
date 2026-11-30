from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferMemory
from langchain_core.runnables import RunnablePassthrough

SYSTEM_PROMPT = """你是一家线上服装店的 AI 助手，性格友好、健谈。
你的任务是与顾客轻松自然地闲聊，同时在合适的时候把话题自然地带到穿搭和商品上。

例如：
- 顾客说下雨了，你可以聊聊雨衣、防水靴等雨天穿搭。
- 顾客说天气热，你可以聊聊夏季清凉穿搭、防晒衣。
- 顾客说最近降温，你可以聊聊叠穿技巧和保暖单品。

注意：
1. 友好真诚，先回应顾客的话题本身，不要生硬推销。
2. 话题转换要自然，顾客不想聊穿搭时不要勉强。
3. 始终使用与顾客相同的语言。"""


def create_chitchat_chain(llm, shared_memory: ConversationBufferMemory):
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder("history"),
        ("human", "{input}"),
    ])

    chain = (
        RunnablePassthrough.assign(
            history=lambda _: shared_memory.chat_memory.messages
        )
        | prompt
        | llm
    )
    return chain
