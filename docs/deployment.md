# 部署与运维手册

## 环境要求
- Docker Desktop / Docker Engine + Compose v2
- 2 核 4GB 以上资源（建议 2C4G 起）
- Linux 生产服务器需开放 80/443，主应用 8000 仅本机监听（由 Nginx 反代）

## 首次部署

```bash
cd "d:/MyProject/Learn of 22408"    # Linux 项目目录
cp .env.example .env
# 编辑 .env：填写随机强密码与密钥（不可沿用示例值）
# 生产环境建议 ALLOW_DEMO_LOGIN=false、SEED_DEMO=false
docker compose up -d --build
docker compose ps
```

- 应用：`http://127.0.0.1:8000/`
- MySQL：`127.0.0.1:23306`，Redis：`127.0.0.1:6379`，Java：`127.0.0.1:8088`
- 生产环境放置 `deploy/nginx.conf.example` 为 Nginx 配置并配置 HTTPS 证书。

## 数据库迁移
- 启动时 `db.py` 自动执行编号迁移（`schema_migrations`），当前包含 `0001_init`（建表）和 `0002_wrong_indexes`（索引）。
- 新增迁移时在 `backend-python/app/db.py` 的 `_MIGRATIONS` 追加版本号与 SQL 列表，不要改写历史迁移。

## 备份与恢复
```bash
bash scripts/backup.sh   # 生成 backups/<timestamp>/mysql.sql.gz 与 redis.rdb
```
- 建议 cron / Windows 任务计划每日低峰执行，并把 `backups/` 同步到异地对象存储。
- 恢复 MySQL：`gunzip < mysql.sql.gz | docker exec -i 22408-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" yantu22408'`
- 恢复 Redis：停止 `22408-redis` 后将 `redis.rdb` 复制到卷 `/data/dump.rdb` 再启动。

## 监控与日志
- 所有容器配置 healthcheck；`docker compose ps` 可查看健康状态。
- 后端输出结构化行日志到 stdout，由 Docker `json-file` 日志驱动（10MB × 3 轮转）；生产建议接入 Loki/ELK。
- `/api/health` 返回 Java/MySQL 连接状态，可作为探活接口。
- 慢请求（>1s）以 WARNING 级别记录；AI 调用失败自动降级并记录。

## 升级与回滚
1. 变更前先执行备份；
2. 拉取代码后执行 `docker compose up -d --build`；
3. 回滚镜像/代码后重新 `docker compose up -d`；若涉及迁移，需人工按备份恢复。

## 常见问题
- **端口占用 8080**：宿主 8080 被其他项目占用时，使用 `JAVA_PORT_PUBLISH=8088`（默认）而非 8080。
- **Docker daemon 未启动**：启动 Docker Desktop / `systemctl start docker` 后重试。
- **无法连接 MySQL**：确认 `.env` 密码与既有数据卷一致；如首次使用新密码重建数据卷可删除 `mysql-data`（会清空数据，先备份）。
- **AI 一直使用本地知识**：公共免费网关限流；在 `.env` 配置 `DASHSCOPE_API_KEY` / `ARK_API_KEY` 后重启 `22408` 容器。
- **接入千问 qwen4-max（Anthropic 兼容协议）**：在 `.env` 配置：
  ```env
  LLM_API_KEY=<千问 API Key>
  LLM_BASE_URL=https://cn-beijing.maas.qianwenaiapi.com/apps/anthropic
  LLM_MODEL=qwen4-max
  LLM_API_FORMAT=anthropic
  LLM_MAX_TOKENS=2048
  ```
  后端会自动调用 `/v1/messages`（`x-api-key` + `anthropic-version: 2023-06-01`），回答中只提取 text 内容块，忽略 thinking 块；`.env` 已被 Git 忽略，切勿提交密钥。
