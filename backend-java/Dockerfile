# ---- 运行阶段（使用宿主机预构建的 Maven jar 与前端构建产物） ----
# 构建前请执行：
#   cd frontend && npm ci && npm run build
#   cd backend-java && mvn -q -B package -DskipTests
FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY backend-java/target/catalog-service-1.0.0.jar app.jar
COPY frontend/dist ./frontend-dist
ENV TZ=Asia/Shanghai \
    APP_STATIC_DIR=/app/frontend-dist
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=25s --retries=12 \
  CMD wget -qO- http://localhost:8080/api/health >/dev/null || exit 1
ENTRYPOINT ["java", "-jar", "app.jar"]
