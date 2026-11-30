FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 构建上下文是仓库根目录，项目在下一级目录
COPY ["智能导购agent/shop-guide-agent/", "/app/"]

RUN pip install -r requirements.txt \
    && python scripts/init_db.py

# Hugging Face Spaces 要求以非 root（UID 1000）运行，且应用目录需可写
RUN useradd -m -u 1000 user \
    && chown -R user:user /app

USER user
ENV HOME=/home/user

EXPOSE 7860

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
