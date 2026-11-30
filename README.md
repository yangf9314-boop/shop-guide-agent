# 智能导购 Agent

基于 FastAPI + LangChain 的电商导购对话助手（商品检索、政策问答、会话记忆）。

完整说明见 [shop-guide-agent/README.md](智能导购agent/shop-guide-agent/README.md)。

## 部署（ModelScope 创空间 · Docker）

- 服务监听 `0.0.0.0:7860`，镜像由根目录 `Dockerfile` 构建
- 运行时需在创空间「设置 → 环境变量」中配置：
  - `DEEPSEEK_API_KEY`
  - `SILICONFLOW_API_KEY`
