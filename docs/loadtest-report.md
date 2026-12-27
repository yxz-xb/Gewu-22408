# 热点接口压测报告

- 生成时间：2026-12-27 19:40:59
- 压测目标：`http://127.0.0.1:8000`（本机 Docker Compose 单实例：Java 21 / Spring Boot 3 核心服务 + MySQL 8 + Redis 7 + Python AI 内部服务）
- 压测方式：每个接口独立压测 8s，固定并发 20（`scripts/bench_hot.py`，基于 httpx 异步客户端）
- 总请求数：17558，错误数：0

## 结果明细

| 接口 | 说明 | 请求数 | QPS | P50 (ms) | P95 (ms) | P99 (ms) | 平均 (ms) | 错误 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `GET /api/health` | 服务健康检查 | 2360 | 295.0 | 38.7 | 209.6 | 302.5 | 68.0 | 0 |
| `GET /api/auth/me` | 当前用户信息 | 2238 | 279.8 | 28.3 | 265.0 | 406.6 | 71.7 | 0 |
| `GET /api/dashboard` | 学习总览聚合（较重） | 2041 | 255.1 | 74.8 | 104.6 | 147.2 | 78.6 | 0 |
| `GET /api/schools` | 院校库列表（82 所） | 943 | 117.9 | 167.4 | 203.9 | 225.1 | 170.8 | 0 |
| `GET /api/schools/{id}` | 院校详情（含分数线） | 2544 | 318.0 | 36.9 | 191.5 | 315.0 | 63.0 | 0 |
| `GET /api/papers` | 试卷列表（71 套） | 832 | 104.0 | 190.0 | 265.3 | 294.9 | 193.7 | 0 |
| `GET /api/papers/{id}` | 试卷详情（公开版） | 1668 | 208.5 | 37.2 | 340.3 | 534.0 | 96.4 | 0 |
| `GET /api/wrongs` | 错题本（MySQL/Redis） | 1188 | 148.5 | 82.3 | 408.0 | 655.2 | 135.8 | 0 |
| `GET /api/notes` | 个人笔记 | 2556 | 319.5 | 37.2 | 189.1 | 290.2 | 62.8 | 0 |
| `GET /api/videos` | 视频精讲列表 | 1188 | 148.5 | 56.1 | 542.9 | 877.4 | 135.4 | 0 |

## RAG 检索延迟

- `GET /api/admin/rag/query`（查询「Cache 地址划分 组相联」，Top-5，5 次中位数）：**57.9 ms**

## 说明与边界

- 该结果为本机 Docker Compose 单实例（Java 核心服务 + MySQL 8 + Redis 7）的基线数据，不代表生产容量；生产环境需结合多实例、独立数据库与真实网络带宽重新评估。
- 本机为 Windows Docker Desktop 环境，端口转发与同机其他容器会带来额外抖动，QPS 与分位延迟仅用于本地基线对比。
- `/api/dashboard` 需要聚合做题记录、错题、笔记、生词与目录数据，是读路径中最重的接口；如成为瓶颈可增加短 TTL 结果缓存。
- 登录/注册/AI 问答等写接口带 Redis 分布式限流（登录 20 次/分钟、AI 问答 30 次/分钟），未纳入并发压测以避免触发 429。
- RAG 检索质量评测（Hit@5 / MRR / 平均延迟）见 `docs/rag-eval-report.md`。
- 压测命令：`python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8 --out docs/loadtest-report.md`（RAG 延迟需管理员账号，可设置 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 或传入 `--admin-username` / `--admin-password`）；也可使用 `loadtest/k6-hot-paths.js` 或 `loadtest/locustfile.py`。
