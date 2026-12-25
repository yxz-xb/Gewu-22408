# ---- 前端构建阶段（源码始终与镜像同步，无需宿主机预构建 dist） ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 运行阶段 ----
# Java jar 由宿主机 Maven 预构建（Java 代码变更时执行）：
#   cd backend-java && mvn -q -B package -DskipTests
# 前端改动无需手动构建，docker compose up -d --build 会自动重新编译前端并写入镜像。
FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY backend-java/target/catalog-service-1.0.0.jar app.jar
COPY --from=web /web/dist ./frontend-dist
ENV TZ=Asia/Shanghai \
    APP_STATIC_DIR=/app/frontend-dist
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=25s --retries=12 \
  CMD wget -qO- http://localhost:8080/api/health >/dev/null || exit 1
ENTRYPOINT ["java", "-jar", "app.jar"]
