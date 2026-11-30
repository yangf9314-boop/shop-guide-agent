import numpy as np

from guide_agent.config import EMBEDDINGS

PRODUCT_ROUTE_NAME = "products"
CHITCHAT_ROUTE_NAME = "chitchat"

# 明确的购物信号词：命中即走导购分支。
# 语义相似度在 0.6 附近容易摇摆，短问句（如"可以开发票吗"）尤其明显，
# 用确定性关键词兜底，避免把商品/政策问题误判成闲聊。
SHOPPING_KEYWORDS = (
    "多少钱", "价格", "价位", "尺码", "尺寸", "库存", "有货", "缺货", "补货",
    "颜色", "材质", "面料", "优惠", "折扣", "促销", "包邮", "运费",
    "退货", "换货", "退款", "售后", "发票", "配送", "发货", "快递",
    "订单", "下单", "购买", "购物车", "加购", "积分", "会员", "保修", "保养", "清洗",
)

# 导购类示例问题：覆盖商品咨询、推荐、价格、库存、尺码、政策等
PRODUCT_SAMPLE = [
    "这条连衣裙多少钱", "这件衬衫有哪些颜色", "这条牛仔裤有货吗", "你们店里有哪些衣服",
    "能推荐几双鞋子吗", "冬季外套有折扣吗", "这件夹克保修多久", "这周有新品上架吗",
    "买衣服包邮吗", "毛衣不合身能退吗", "你们最畅销的衣服是哪款", "有环保材质的衣服吗",
    "这些T恤是哪里生产的", "这条围巾能礼品包装吗", "这两条裤子有什么区别", "购物有会员积分吗",
    "这件衬衫是什么面料的", "这条裙子有大一码的吗", "这双鞋适合跑步吗", "网购的退货政策是什么",
    "能推荐一件保暖的冬装吗", "夏天的连衣裙有促销吗", "真丝衬衫怎么清洗保养", "裤子可以修改裤长吗",
    "这身衣服配什么配饰好看", "这副太阳镜是偏光的吗", "有人造皮革的包吗", "修身款和常规款有什么区别",
    "有小个子的尺码吗", "店里最新的流行趋势是什么", "有防水的冲锋衣吗", "正装大概什么价位",
    "有可持续环保系列吗", "帮我挑一条参加婚礼的裙子", "袜子的含棉量是多少", "有防晒衣吗",
    "哪个牌子的鞋最舒服", "店里支持礼品卡吗", "手表保修政策是什么", "你们有哪些款式的牛仔裤",
    "推荐300元以内的连衣裙", "300元以内有什么裙子", "预算300元想买条裙子",
    "推荐几款性价比高的连衣裙", "有什么便宜好看的衣服推荐",
]

# 闲聊类示例问题：与购物无关的日常对话
CHITCHAT_SAMPLE = [
    "你喜欢看电影吗", "你最喜欢吃什么", "今天天好蓝啊", "你会说中文吗",
    "你那边天气怎么样", "你有什么爱好", "你怎么看人工智能", "给我讲个笑话",
    "你最喜欢哪本书", "你相信外星人吗", "如果可以去任何地方旅行你想去哪", "人生的意义是什么",
    "你养宠物吗", "你喜欢什么类型的音乐", "如果你有超能力你想会什么", "你收到过最好的建议是什么",
    "你今天过得怎么样", "你会做梦吗", "你最喜欢哪个季节", "如果能见到一位历史人物你想见谁",
    "你最喜欢什么节日", "你相信有鬼吗", "你心中完美的一天是什么样的",
    "你最喜欢哪种菜系", "你有什么害怕的东西吗", "你童年最快乐的回忆是什么", "如果能穿越你想去哪个年代",
    "你喜欢看什么运动比赛", "你喜欢山还是海", "你最喜欢什么桌游", "如果你能变成一种动物你选什么",
    "你去KTV必点什么歌", "你相信一见钟情吗", "你平时怎么放松", "如果请你吃晚餐你想吃什么",
    "你最喜欢什么口味的冰淇淋", "你有什么隐藏技能吗", "你最喜欢哪句名言", "如果你中彩票了第一件事买什么",
]


def cosine_similarity(a, b) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def top_mean(scores: list, k: int = 3) -> float:
    """取前 k 名相似度的平均值：比单条最大值更稳，避免个别离群样例带偏判定。"""
    top = sorted(scores, reverse=True)[:k]
    return sum(top) / len(top)


class SemanticRouter:
    """基于 Embedding 余弦相似度的意图路由。

    启动时将两类示例问题批量转为向量；用户提问与每类示例逐一计算
    相似度，取各类前 3 名的平均分，更像哪一类就分发到哪条链路。
    """

    def __init__(self):
        self.product_embeddings = EMBEDDINGS.embed_documents(PRODUCT_SAMPLE)
        self.chitchat_embeddings = EMBEDDINGS.embed_documents(CHITCHAT_SAMPLE)

    def guide(self, query: str) -> str:
        if any(word in query for word in SHOPPING_KEYWORDS):
            return PRODUCT_ROUTE_NAME
        query_embedding = EMBEDDINGS.embed_query(query)
        product_score = top_mean([
            cosine_similarity(query_embedding, emb) for emb in self.product_embeddings
        ])
        chitchat_score = top_mean([
            cosine_similarity(query_embedding, emb) for emb in self.chitchat_embeddings
        ])
        return PRODUCT_ROUTE_NAME if product_score >= chitchat_score else CHITCHAT_ROUTE_NAME
