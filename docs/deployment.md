# 部署与运维手册

## 环境要求
- Docker Desktop / Docker Engine + Compose v2
- 2 核 4GB 以上资源（建议 2C4G 起）
- Linux 生产服务器需开放 80/443，主应用 8000 仅本机监听（由 Nginx 反代）

## 首次部署

```bash
cd /path/to/Learning\ of\ 22408    # 项目目录
cp .env.example .env
# 编辑 .env：填写随机强密码与密钥（不可沿用示例值）
# 生产环境设置 APP_ENV=production、ALLOW_DEMO_LOGIN=false、SEED_DEMO=false
docker compose up -d --build
docker compose ps
```

- 应用：`http://127.0.0.1:8000/`
- MySQL：`127.0.0.1:23306`，Redis：`127.0.0.1:6379`，Java：`127.0.0.1:8088`
- 生产环境放置 `deploy/nginx.conf.example` 为 Nginx 配置并配置 HTTPS 证书。

## 数据库迁移
- 启动时 `db.py` 自动执行编号迁移（`schema_migrations`），当前包含 `0001_init`（建表）、`0002_wrong_indexes`（索引）、`0003_learning_tables`（笔记/生词/做题记录/内容覆盖/审计表 + 用户角色列）。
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
- `/api/health` 返回 JSON 探活状态（`status`/`redis`/`mysql`/`java` 等），可作为容器与负载均衡探活接口。
- 开发环境 `/api/health` 额外返回 `mysql` 详细状态（含连接池统计）、`sync`（补偿队列 pending/dead/flushed）与 `rag`（索引文档数/构建时间）；生产环境只返回状态布尔值，内部细节统一在管理员 `/api/admin/overview` 查看。
- 慢请求（>1s）以 WARNING 级别记录；AI 调用失败自动降级并记录。
- 管理后台「运营概览」展示路由 P95、Web Vitals 分位、补偿队列与最近审计；`/api/metrics`（管理员）与 `/api/metrics/prometheus`（`X-Internal-Key`）可供监控系统采集。
- 前端 Web Vitals 通过 `POST /api/metrics/web-vitals` 上报（LCP/FCP/CLS/INP/TTFB），管理端按近 500 次采样展示 P50/P75/P95。

## 管理后台与管理员账号
- 公开注册一律是普通用户；演示账号 `202422408` 也固定为普通用户，不再拥有管理员权限。
- 管理员只能通过以下两种方式产生：
  1. `.env` 设置 `ADMIN_USERNAME`、`ADMIN_PASSWORD`、`ADMIN_NAME`，启动时仅当账号不存在才创建（不覆盖已有密码）；Docker 默认 `yxz-xb` / `123456` 仅用于本地开发，生产必须改为强密码（生产模式要求 ≥8 位，否则拒绝启动）；
  2. 命令行创建：`cd backend-python && python -m app.create_admin <登录名> --name 显示名`（缺省交互输入密码，避免留在命令历史）。
- 登录页左侧品牌区下方提供「管理员登录」入口，登录后进入独立的响应式管理端 `/admin`（运营概览、院校分数线、题库管理、视频管理、用户管理）。
- 管理员可维护院校分数线、题目答案/解析、视频信息，修改以覆盖补丁保存并记录审计日志，可随时重置为原始内容；普通用户修改密码后旧 token 立即失效。

## 微信小程序部署
- 小程序源码位于仓库 `miniprogram/`，使用微信开发者工具导入该目录。
- 开发联调：`miniprogram/app.js` 的 `globalData.baseUrl` 默认 `http://127.0.0.1:8000`；开发者工具「详情 → 本地设置」勾选「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」。后端可用 `.env` 的 `WX_DEV_MODE=true`（仅非生产环境生效）或留空 `WX_APPID`/`WX_SECRET` 走开发降级登录。
- 生产发布：在微信公众平台配置小程序 AppID，后端 `.env` 设置 `WX_APPID`、`WX_SECRET`，关闭 `WX_DEV_MODE`；将 `miniprogram/app.js` 的 `baseUrl` 改为已备案的 HTTPS 域名并在公众平台配置 request 合法域名。
- 微信登录接口 `POST /api/auth/wechat` 会用 `code` 调用 `jscode2session` 换 openid 并自动建档为普通用户；生产环境不会启用任何降级 openid。
- 常用环境变量：`TRUST_PROXY` / `TRUSTED_PROXIES`（反向代理下解析真实 IP）、`OUTBOX_MAX_SIZE`（补偿队列上限，默认 2000）、`MAX_BODY_BYTES`（请求体上限，默认 256KB）、`APP_ENV=production`。
- 生产模式（`APP_ENV=production`）启动校验：`JWT_SECRET`/`INTERNAL_API_KEY`/`ADMIN_PASSWORD` 强度、`WX_DEV_MODE=false`、`WX_APPID`/`WX_SECRET` 成对、`ALLOW_DEMO_LOGIN=false` 且 `SEED_DEMO=false`，任一项不满足会拒绝启动；同时关闭 `/docs`、`/redoc`、`/openapi.json`。
- 使用 [deploy/nginx.conf.example](../deploy/nginx.conf.example) 时已包含 SSE 专用 location（关闭 `proxy_buffering`、延长读超时），并需在 `.env` 设置 `TRUST_PROXY=true`、`TRUSTED_PROXIES=127.0.0.1`。

## AI 与 RAG 配置
- **可插拔 Embedding**：`EMBEDDING_PROVIDER=auto`（默认）时，配置 `EMBEDDING_BASE_URL` + `EMBEDDING_API_KEY` 走 OpenAI 兼容 `/embeddings`（`EMBEDDING_MODEL` 默认 `text-embedding-3-small`，`EMBEDDING_BATCH_SIZE=32`）；未配置或调用失败自动退回本地 512 维特征哈希向量，并可离线运行。`EMBEDDING_PROVIDER=hash` 可强制使用本地向量。
- **混合检索与重排**：`RAG_HYBRID_ALPHA=0.65` 控制向量分与词法覆盖分的权重；`RAG_RERANK=true` 开启标题命中/覆盖度启发式重排。索引统计（`/api/health` 开发模式、`/api/admin/overview` 的 `rag.embedding`）会展示当前提供方、模型、维度与权重。
- **RAG 评测**：
  ```bash
  cd backend-python
  # 需要 Java 内容服务可用；本地可使用 JAVA_BASE_URL=http://127.0.0.1:8088
  python -m app.rag_eval --k 5 --out ../docs/rag-eval-report.md --min-hit-rate 0.6
  ```
  输出 Hit@k、MRR、平均检索延迟与逐条明细，退出码非 0 表示未达阈值；管理员也可在运营概览点击「运行 RAG 评测」或调用 `POST /api/admin/rag/eval`。当前基线见 [rag-eval-report.md](rag-eval-report.md)。
- **LLM 调用观测**：管理员运营概览与 `GET /api/admin/ai/observability` 展示调用次数、成功率、降级/失败、平均延迟、Token 用量（流式/缺失 usage 时按字符估算并标记）、按供应商/模式聚合、Prompt 版本与最近调用；`/api/metrics` 包含 `ai` 快照，Prometheus 新增 `llm_calls_total`、`llm_tokens_total`、`llm_fallback_total`、`llm_errors_total`、`llm_latency_ms_total` 等计数。
- **内容安全与合规**：`AI_CONTENT_MODERATION=true`（默认）启用输入清洗、提示词注入检测、违规短语拦截与输出审核；回答接口与页面均带 AI 生成提示，Prompt 模板版本记录在 `ai_engine.PROMPT_VERSION`。上线前请阅读 [privacy.md](privacy.md)。
- **官方模型优先**：生产环境建议配置 `LLM_API_KEY`（OpenAI 兼容或 Anthropic 兼容）或 `DASHSCOPE_API_KEY`/`ARK_API_KEY`，并把 `FREE_LLM_ENABLED=false` 关闭公共免费通道。

## 测试与 CI
- 本地后端：`cd backend-python && python -m pytest tests -q`（54 个用例，含接口集成、SSE 降级、连接池、熔断、补丁校验、RAG 线程卸载、可插拔 Embedding、混合检索、RAG 评测、LLM 观测、AI 护栏与生产配置校验）；未配置 `MYSQL_HOST` 时真实 MySQL 集成用例自动跳过。
- 真实 MySQL 集成测试：设置 `MYSQL_HOST`/`MYSQL_PORT`/`MYSQL_USER`/`MYSQL_PASSWORD`/`MYSQL_DATABASE` 后运行 `python -m unittest tests.test_mysql_integration -v`，覆盖迁移、用户/笔记/错题/生词/做题记录/覆盖层/审计读写、连接池复用与 outbox 重放。
- 前端：`cd frontend && npm test && npm run typecheck && npm run lint && npm run format:check && npm run build`。
- CI（`.github/workflows/ci.yml`）包含 `frontend`、`python-tests`、`python-mysql`（MySQL 8 service 跑真实集成测试）、`java-build`、`validate-data`、`e2e` 六个 job。

## MySQL 故障与补偿同步
- MySQL 不可用或写入失败时，写操作进入 Redis 队列 `sync:outbox`；后台任务每 `SYNC_INTERVAL_SECONDS`（默认 10 秒）重放，MySQL 恢复后自动追平。
- 重放前会比对 Redis 当前版本，跳过已被更新版本覆盖的旧快照；队列超过 `OUTBOX_MAX_SIZE`（默认 2000）时丢弃最旧操作并告警。
- 单条操作重试超过 `OUTBOX_MAX_RETRIES`（默认 5 次）进入死信队列 `sync:dead`；可在管理后台点击「立即补偿同步」或调用 `POST /api/admin/sync/flush`。
- MySQL 访问使用内置连接池（`db._ConnPool`）并在取用前 `ping` 自检；探测失败后 15 秒冷却期内快速失败、2 秒连接超时，避免数据库故障拖慢整个服务。
- 排查命令：`docker exec 22408-redis redis-cli -a "$REDIS_PASSWORD" LLEN sync:outbox`（及 `LLEN sync:dead`）。

## 压测
```bash
# 本地基准（输出 QPS / P50 / P95 / P99，写入 docs/loadtest-report.md）
python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8 --out docs/loadtest-report.md
# k6（需安装 k6）
k6 run -e BASE_URL=http://127.0.0.1:8000 loadtest/k6-hot-paths.js
# Locust（需 pip install locust）
locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 5 -t 60s
```
实测结果与优化前后对比见 `docs/loadtest-report.md`。

## 升级与回滚
1. 变更前先执行备份；
2. 拉取代码后执行 `docker compose up -d --build`；
3. 回滚镜像/代码后重新 `docker compose up -d`；若涉及迁移，需人工按备份恢复。

## 常见问题
- **端口占用 8080**：宿主 8080 被其他项目占用时，使用 `JAVA_PORT_PUBLISH=8088`（默认）而非 8080。
- **Docker daemon 未启动**：启动 Docker Desktop / `systemctl start docker` 后重试。
- **无法连接 MySQL**：确认 `.env` 密码与既有数据卷一致；如首次使用新密码重建数据卷可删除 `mysql-data`（会清空数据，先备份）。
- **AI 一直使用本地知识**：公共免费网关限流；在 `.env` 配置 `DASHSCOPE_API_KEY` / `ARK_API_KEY` 或 `LLM_API_KEY` 后重启 `22408` 容器；管理端「AI 调用观测」可查看降级原因与最近调用记录。
- **想提升检索效果 / 更换向量模型**：配置 `EMBEDDING_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL` 后重启，并在管理端点「重建 RAG 索引」；无法连接远程 Embedding 时会自动记录 `embedding_fallback_total` 并退回本地哈希向量。
- **接入千问 qwen4-max（Anthropic 兼容协议）**：在 `.env` 配置：
  ```env
  LLM_API_KEY=<千问 API Key>
  LLM_BASE_URL=https://cn-beijing.maas.qianwenaiapi.com/apps/anthropic
  LLM_MODEL=qwen4-max
  LLM_API_FORMAT=anthropic
  LLM_MAX_TOKENS=2048
  ```
  后端会自动调用 `/v1/messages`（`x-api-key` + `anthropic-version: 2023-06-01`），回答中只提取 text 内容块，忽略 thinking 块；`.env` 已被 Git 忽略，切勿提交密钥。
