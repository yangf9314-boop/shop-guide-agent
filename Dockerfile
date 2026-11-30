FROM modelscope-registry.cn-beijing.cr.aliyuncs.com/modelscope-repo/python:3.10

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /home/user/app

# 构建上下文是仓库根目录，项目在下一级目录
COPY ["智能导购agent/shop-guide-agent/", "/home/user/app/"]

RUN pip install -r requirements.txt \
    && python scripts/init_db.py

EXPOSE 7860

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
