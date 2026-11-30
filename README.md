---
title: 智能导购 Agent
emoji: 🛍️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# 智能导购 Agent

基于 FastAPI + LangChain 的电商导购对话助手（商品检索、政策问答、会话记忆）。

完整说明见 [shop-guide-agent/README.md](智能导购agent/shop-guide-agent/README.md)。

## 运行方式

容器在 7860 端口启动，运行时需在 Space 的 Settings → Variables and secrets 中配置：

- `DEEPSEEK_API_KEY`
- `SILICONFLOW_API_KEY`
