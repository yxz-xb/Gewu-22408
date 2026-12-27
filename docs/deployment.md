# 部署与运维手册

## 环境要求

- Docker 与 Docker Compose（推荐部署方式）
- 本地开发：Java 21 + Maven 3.9+、Node.js 22、Python 3.11+、Redis 7、可选 MySQL 8
- 浏览器访问端口：默认宿主机 `8000`（`APP_PORT` 可改），映射到 Java 核心服务容器端口 `8080`

## 首次部署

```bash
cp .env.example .env
# 编辑 .env：填写随机强密码与密钥（不可沿用示例值）
# 生成示例：openssl rand -hex 32
# 生产环境设置 APP_ENV=production、ALLOW_DEMO_LOGIN=false、SEED_DEMO=false

# 构建 Java jar（Java 容器镜像直接打包运行产物；前端由镜像多阶段构建自动编译，无需手动 build dist）
(cd backend-java && mvn -q -B package -DskipTests)

docker compose up -d --build
docker compose ps
curl -s http://localhost:8000/api/health
```

容器拓扑：

| 服务 | 容器名 | 端口 | 说明 |
| --- | --- | --- | --- |
| `java` | `22408-java` | `8000 -> 8080` | Java 核心业务 + 前端托管 + AI 网关（唯一对外入口） |
| `python` | `22408-ai` | 仅容器内网 `8001` | Python AI 服务（RAG / 大模型 / 会话 / 观测） |
| `mysql` | `22408-mysql` | `127.0.0.1:23306 -> 3306` | 账号与学习数据持久化 |
| `redis` | `22408-redis` | `127.0.0.1:6379 -> 6379` | 缓存、限流、补偿队列、AI 会话 |

Java 镜像采用多阶段构建：`node:22-alpine` 阶段执行 `npm ci && npm run build` 生成前端产物，`eclipse-temurin:21-jre-alpine` 运行阶段打包宿主机预构建的 `backend-java/target/catalog-service-1.0.0.jar` 与前端构建产物到 `/app/frontend-dist`；Python 镜像安装 `backend-python/requirements.txt` 并运行 `uvicorn app.ai_main:app`（8001）。

## 数据库迁移

- Java 启动时自动执行 `CREATE TABLE IF NOT EXISTS users (...)` 与 `gw_docs(...)`，无需手工迁移。
- `users` 保持与历史版本兼容（含 `role` 列与 `data JSON` 完整文档）；历史学习数据若此前写入 Redis 仍可直接读取，新写入进入 `gw_docs`（`kind = note / vocab / wrong / attempt / override / audit`）。
- 已有 MySQL 库会被复用；若数据库不存在且账号有权限，Java 会自动创建数据库。

## 备份与恢复

```bash
bash scripts/backup.sh
# 输出到 backups/<时间戳>/mysql.sql.gz 与 redis.rdb
```

- MySQL 备份使用 `docker exec 22408-mysql mysqldump`（密码从 `.env` 读取）。
- Redis RDB 通过 `docker exec 22408-redis redis-cli -a <password> --rdb` 导出。
- 恢复：`gunzip < mysql.sql.gz | docker exec -i 22408-mysql mysql -u...`；Redis 将 RDB 放入 `redis-data` 卷后重启。

## 监控与日志

- `GET /api/health`：生产仅返回布尔状态；开发环境返回 MySQL 细节、同步队列、RAG 与 AI Provider 状态。
- `GET /api/metrics`（管理员）：进程内请求计数、路由延迟 P50/P95/P99、Web Vitals、同步队列、RAG 与 AI 观测。
- `GET /api/metrics/prometheus`（`X-Internal-Key`）：Prometheus 文本格式，可直接配置抓取。
- 管理后台「运营概览」展示注册用户、MySQL 状态、补偿队列、RAG 文档数、Web Vitals、热点接口延迟与最近调用。
- 日志：`docker compose logs -f java python`，每条请求带 `X-Request-ID`；>1s 的请求记为 WARN。

## 管理后台与管理员账号

管理员只能通过 `.env` 的 `ADMIN_USERNAME` / `ADMIN_PASSWORD` / `ADMIN_NAME` 在 Java 启动时引导创建（仅当账号不存在时才创建，不覆盖已有密码）；公开注册与演示账号永远为普通用户。

- 登录页点击「管理员登录」，输入管理员账号密码进入 `/admin`。
- 管理员可维护院校 / 分数线、题库、视频（补丁覆盖、软删除、一键恢复原始数据），调整用户角色（不能取消自己），查看审计日志，执行 RAG 重建 / 评测、补偿同步。
- 生产环境要求 `ADMIN_PASSWORD` ≥ 8 位，且必须设置 `ALLOW_DEMO_LOGIN=false`、`SEED_DEMO=false`。

## 微信小程序部署

- 在 `.env` 配置 `WX_APPID` 与 `WX_SECRET`（两者必须同时配置），Java 调用 `jscode2session` 换取 openid 自动建档普通用户。
- 开发环境未配置微信密钥时可开 `WX_DEV_MODE=true`（仅非生产生效，使用 `dev_{devId/code}` 作为 openid）；生产必须关闭。
- 小程序请求域名指向部署后的 Java 入口（默认 8000 端口）。

## AI 与 RAG 配置

- `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`：OpenAI 兼容自定义模型优先；支持 Anthropic 兼容协议（设置 `LLM_API_FORMAT=anthropic` 或 base_url 包含 `/anthropic`）。
- `FREE_LLM_ENABLED=true`：未配置自定义模型时自动尝试免费网关，失败自动回退内置教研知识引擎。
- `ARK_API_KEY` / `DASHSCOPE_API_KEY`：可选官方免费额度 Key。
- `EMBEDDING_PROVIDER=auto`：配置 `EMBEDDING_BASE_URL` + `EMBEDDING_API_KEY` 时走远程 `/embeddings`，否则使用本地特征哈希 512 维；远程失败自动降级哈希。
- `RAG_HYBRID_ALPHA`（默认 0.65）控制向量分与词法分融合权重；`RAG_RERANK` 控制启发式重排。
- `AI_CONTENT_MODERATION=true` 开启输入审核、提示词注入检测、输出违规词拦截与安全兜底。
- 管理后台可执行「重建 RAG 索引」「运行 RAG 评测」；`POST /api/admin/rag/query` 用于检索调试。
- Python AI 服务不暴露宿主机端口；所有内部接口要求 `X-Internal-Key`（两端一致）。

## 内容库年度自动更新

- 内置 `backend-java/src/main/resources/data/` 下 `schools.json`（院校分数线）、`routes.json`（学习路线）、`videos.json`（视频精讲）、`papers.json`（真题试卷）作为兜底数据，`meta.year` 表示内容版本年份（当前 2026；未填时从 `meta.years` 最大年份或 `meta.updatedAt` 推导）。
- 配置 `SCHOOL_FEED_URL` / `ROUTE_FEED_URL` / `VIDEO_FEED_URL` / `PAPER_FEED_URL`（JSON 结构与对应数据文件一致）后，Java 服务启动 20 秒后及每 6 小时（`CATALOG_SYNC_INTERVAL_MS`，默认 `21600000`）自动拉取远端清单。
- 仅当远端版本年份更大（如 2027），或同年但 `meta.updatedAt` 更新，且通过字段 / 数量 / id 唯一性校验时，才切换为最新快照并持久化到 Redis（`content:catalog:snapshot:{kind}`）与 MySQL（`gw_docs` 的 `catalog_snapshot`），同时触发 RAG 索引失效；拉取失败或校验不通过继续使用当前版本。
- 院校分数线：新一年数据需为院校补充 `score{年份}`（如 `score2027`，建议同步更新 `meta.years`）；后端会同时按 `meta.years` 与 `score{年份}` 字段识别最新年份，自动计算最新复试线、近三年均值并重建近三年 `history` 趋势，前端与后台管理无需改代码。
- 真题试卷：在 `papers` 中追加新一年试卷（含完整 `questions`）并更新 `meta.years`，用户端年份筛选、套卷模考与逐题练习会自动出现最新真题。
- Docker Compose 默认把四个 Feed 指向本仓库 main 分支的对应数据文件：后续把新一年（如 2027）数据更新进仓库后，运行中的服务会自动切换到最新版，无需重新构建镜像；把某项 Feed 留空可关闭该项远端同步。
- 管理后台「运营概览」底部展示四类内容库版本与最近检查状态，可点击「检查全部更新」（`POST /api/admin/catalog/sync`）；「视频管理」顶部也可单独检查视频更新；用户端视频页显示当前版本年份。

## 测试与 CI

```bash
# Java 单测（设置 MYSQL_HOST / REDIS_HOST 时会同时执行真实 MySQL/Redis 集成测试，否则自动跳过）
cd backend-java && mvn -q -B test
# Python AI 单测
cd backend-python && python -m unittest discover -s tests -v
# 前端校验
cd frontend && npm test && npm run typecheck && npm run lint && npm run format:check && npm run build
# E2E（启动 Java 8000 + Python 8001 后）
cd frontend && npx playwright test
```

CI 作业：`frontend`、`python-tests`、`java-build`、`validate-data`、`e2e`。`java-build` 通过 MySQL 8 与 Redis 7 service 提供真实依赖，自动执行 `MysqlPersistenceTest`（建表、用户/文档读写、写穿与 outbox 补偿、缓存回源）；本地未设置 `MYSQL_HOST` 时该集成测试自动跳过。E2E 在 CI 中启动独立 Redis、Python AI（8001）与 Java（8000，使用 `ADMIN_USERNAME=e2e_admin` 引导管理员），由 Playwright 覆盖学习闭环、AI 流式问答与 RAG 来源、RBAC 管理后台。

## MySQL 故障与补偿同步

- 写路径先写 Redis，再同步 MySQL；MySQL 不可用（或未配置）时写操作进入 Redis `sync:outbox`，后台任务每 10 秒重放（`SYNC_INTERVAL_MS`），超过 `OUTBOX_MAX_RETRIES` 进入 `sync:dead`。
- 队列长度上限 `OUTBOX_MAX_SIZE`，超限丢弃最旧操作并计数。
- 管理员可在后台执行「立即补偿同步」或 `POST /api/admin/sync/flush`。
- 读路径优先 Redis；缓存缺失时按 hydrated 标记从 MySQL 回源并回填。

## 压测

```bash
# 本地基准（输出 QPS / P50 / P95 / P99，写入 docs/loadtest-report.md；RAG 延迟需管理员账号）
ADMIN_USERNAME=... ADMIN_PASSWORD=... python scripts/bench_hot.py --base http://127.0.0.1:8000 --out docs/loadtest-report.md
# k6 / Locust 脚本见 loadtest/
```

## 升级与回滚

```bash
git pull
docker compose build java python
docker compose up -d
```

- Java 镜像包含前端构建产物，升级后无需单独部署前端。
- 回滚：`git checkout <tag/commit>` 后重新 `docker compose up -d --build`；数据在 MySQL/Redis 卷中保持不变，`gw_docs` 结构向后兼容。

## 常见问题

1. **页面 404 或提示前端未构建**：确认 Java 镜像构建成功且 `APP_STATIC_DIR` 指向前端产物目录；本地运行可先执行 `cd frontend && npm run build` 并设置 `APP_STATIC_DIR=frontend/dist`。
2. **改了前端但页面还是旧的**：前端由 Java 镜像多阶段构建自动编译，执行 `docker compose up -d --build` 后强制刷新浏览器（`Ctrl+F5`）；可用 `curl -s http://localhost:8000/ | grep assets/index-` 核对入口 JS 文件名是否更新。
3. **AI 问答返回 503**：检查 `22408-ai` 容器健康状态、`AI_SERVICE_URL` 与两端 `INTERNAL_API_KEY` 是否一致；`docker compose logs python` 查看原因。
4. **登录 / 注册 429**：触发 Redis 限流（登录 20 次/分钟、注册 10 次/分钟、AI 问答 30 次/分钟），等待重试窗口；反向代理部署时确认 `TRUST_PROXY` 与 `TRUSTED_PROXIES` 配置正确。
5. **管理后台接口 403**：使用管理员账号登录；普通用户与演示账号恒为普通角色，角色只能在 `.env` 引导或管理后台由管理员调整。
6. **生产启动失败并提示配置不安全**：按日志逐项修复 `JWT_SECRET`、`INTERNAL_API_KEY`、`ADMIN_PASSWORD`、`WX_*`、`SEED_DEMO` / `ALLOW_DEMO_LOGIN`。
7. **MySQL 显示降级**：确认 `MYSQL_HOST` 等环境变量、账号权限与容器健康检查；期间系统仍可使用 Redis 与补偿队列。
