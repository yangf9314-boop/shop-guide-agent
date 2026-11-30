# 智能导购 Agent

一个服装店 AI 导购助手的完整实现，从商品推荐、尺码库存查询到店铺政策咨询（退换货、运费、积分、发票等）。同时包含会话级长期记忆：按 session\_id 隔离对话，服务重启后记忆不丢失。

***

## 功能一览

| 能力                 | 实现                                   | 验证                  |
| ------------------ | ------------------------------------ | ------------------- |
| 商品推荐 / 价格 / 库存查询   | Text-to-SQL：自然语言 → SQLite 查询         | 33 条验收用例全部通过        |
| 店铺政策问答（退换货、运费、积分等） | FAISS 向量检索 + RAG                     | 6 条政策用例 100% 命中原文要点 |
| 路由分发（导购 vs 闲聊）     | Embedding 相似度 + 关键词兜底                | 9/9 路由准确率           |
| 多轮上下文记忆            | LangChain 短期记忆（最近 5 轮）+ SQLite 长期持久化 | 跨 session 隔离 + 重启不丢 |
| 防幻觉                | 事实校验（回答数字 vs 工具返回）+ 边界拒绝             | 4 条幻觉用例 100% 通过     |
| 能力边界               | 加购/下单/支付类请求硬拒绝，不假装成功                 | 回归用例验证              |

## 技术栈

| 组件        | 选型                      | 为什么                                     |
| --------- | ----------------------- | --------------------------------------- |
| Web 框架    | FastAPI                 | 参数校验、自动 `/docs` 页面、部署友好（非 Flask 是因为更现代） |
| 对话框架      | LangChain               | Agent 编排 + Memory + Tool 抽象，社区成熟        |
| LLM       | DeepSeek deepseek-chat  | 中文理解好，性价比高                              |
| Embedding | 硅基流动 bge-m3             | 中文向量质量优秀                                |
| 商品数据      | SQLite（42 条 SKU）        | 演示级项目，不需要 PostgreSQL                    |
| 政策检索      | FAISS 向量索引              | 42 条商品的体量下比关键词搜索更准（同义词召回）               |
| 会话记忆      | SQLite chat\_sessions 表 | 演示级项目，按 session\_id 隔离，比 Redis 轻        |

## 架构

```
浏览器（带 session_id）
   ↓ POST /api/chat
FastAPI 参数校验
   ↓
SQLite 读取该 session 最近 5 轮 → 组装短期记忆
   ↓
语义路由（Embedding 相似度 + 关键词兜底）
   ↓                    ↓
 导购 Agent            闲聊 Chain
   ↓                    ↓
 Text-to-SQL          LLM 直接回答
 或 FAISS 检索
   ↓
事实校验（回答 vs 工具结果）
   ↓
本轮问答写回 SQLite
   ↓
返回 JSON
```

**核心设计原则：业务逻辑零改动，只换壳。** 二期从 Flask 迁到 FastAPI、加长期记忆，只改了入口层和记忆存储层，Agent/Router/Tools 全部不动——证明一期的分层是成立的。

## 快速开始

### 1. 克隆 + 安装

```bash
git clone <your-repo-url>
cd shop-guide-agent

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
# 然后编辑 .env，填入你自己的 API Key
```

| 变量                    | 用途                    |
| --------------------- | --------------------- |
| `DEEPSEEK_API_KEY`    | LLM 对话（deepseek-chat） |
| `SILICONFLOW_API_KEY` | 向量 Embedding（bge-m3）  |

### 3. 初始化商品库

```bash
python scripts/init_db.py
```

会从 `data/products.csv` 创建 `data/products.db`，同时构建 FAISS 索引（首次运行时自动完成，也可手动执行 `init_db.py`）。

### 4. 启动服务

```bash
uvicorn app:app --host 0.0.0.0 --port 5001
```

浏览器打开 **<http://localhost:5001>** 就能看到聊天界面。

## 测试

```bash
python scripts/run_eval.py
```

自动跑 33 条一期验收用例 + 5 条二期新增用例，输出 Markdown 格式的测试报告。

| 分组      | 数量 | 覆盖范围                                                   |
| ------- | -- | ------------------------------------------------------ |
| A 路由准确性 | 9  | 导购 vs 闲聊的分发                                            |
| B 商品检索  | 6  | Text-to-SQL 正确性 + 过滤条件                                 |
| C 政策检索  | 6  | RAG 命中原文                                               |
| D 多轮记忆  | 4  | 上下文承接 + 能力边界                                           |
| E 防幻觉   | 4  | 库外商品、越权问题的拒绝                                           |
| F 闲聊体验  | 4  | 语气自然 + 不硬推                                             |
| G 二期新增  | 5  | 同 session 记忆 / 重启持久化 / 多 session 隔离 / 空输入边界 / /docs 页面 |

## 目录结构

```
shop-guide-agent/
├── app.py                       # FastAPI 入口
├── requirements.txt
├── .env.example                 # API Key 模板
├── guide_agent/
│   ├── agent.py                 # 导购 Agent（含事实校验防幻觉）
│   ├── router.py                # 语义路由（Embedding + 关键词兜底）
│   ├── chain.py                 # 闲聊 Chain
│   ├── memory_store.py          # SQLite 会话存储（长期记忆）
│   ├── config.py                # LLM / Embedding 初始化
│   └── tools/
│       ├── product_search.py    # Text-to-SQL 商品检索
│       └── policy_search.py     # FAISS 政策检索
├── data/
│   ├── products.csv             # 42 条商品源数据
│   ├── products.db              # SQLite（脚本运行时自动创建）
│   ├── policy.txt               # 店铺政策原文
│   └── datastore/               # FAISS 索引（脚本运行时自动创建）
├── scripts/
│   ├── init_db.py               # 初始化商品库 + FAISS
│   └── run_eval.py              # 批量验收测试
├── templates/index.html         # 中文聊天 UI
├── 测例.md                       # 完整验收用例说明
├── 开发文档.md                   # 项目开发历程
├── 第二阶段-增量说明.md           # Phase 2 设计文档
└── 测试记录/                     # 历次测试结果归档
    ├── 基线结果.md
    ├── 2026-11-30.md
    └── 2026-11-30-phase2.md
```

##
