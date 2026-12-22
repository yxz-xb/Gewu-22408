# ---- Python AI 服务（仅内部网络：RAG 检索 / 大模型问答 / 会话 / AI 观测） ----
FROM python:3.11-slim
WORKDIR /srv
COPY backend-python/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend-python/app ./app
ENV REDIS_URL=redis://redis:6379/0 \
    JAVA_BASE_URL=http://java:8080
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=4s --start-period=10s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/healthz', timeout=3)" || exit 1
CMD ["uvicorn", "app.ai_main:app", "--host", "0.0.0.0", "--port", "8001"]
