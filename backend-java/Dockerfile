# ---- 运行阶段（使用已构建的 Maven 可执行 jar） ----
FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY backend-java/target/catalog-service-1.0.0.jar app.jar
ENV TZ=Asia/Shanghai
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=20s --retries=12 \
  CMD wget -qO- http://localhost:8080/api/health >/dev/null || exit 1
ENTRYPOINT ["java", "-jar", "app.jar"]
