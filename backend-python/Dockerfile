# ---- 前端构建阶段 ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 运行阶段 ----
FROM python:3.11-slim
WORKDIR /srv
COPY backend-python/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend-python/app ./app
COPY --from=web /web/dist ./frontend-dist
ENV STATIC_DIR=/srv/frontend-dist \
    REDIS_URL=redis://redis:6379/0 \
    JAVA_BASE_URL=http://java:8080
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
