# 数据与内容说明

## 数据文件

位于 `backend-java/src/main/resources/data/`，启动时由 `DataStore` 载入只读内存：

| 文件 | 内容 | 规模 |
| --- | --- | --- |
| `schools.json` | 22408 院校库、近三年参考分数线、校园照片路径、特色与简介 | 82 所 |
| `routes.json` | 7 条学习路线（408 四科 + 数学二 + 英语二 + 政治），每条含 4 阶段 `nodes`、`syllabus`、`focus` | 7 条路线 |
| `videos.json` | 20 节精选精讲（`scenes` 约 12 节 + `quiz` 5 题）+ 11 门 B 站课程完整 `chapters` | 20 节 / 11 门课 |
| `papers.json` | 2009—2026 真题 71 套、2754 道题（含阅读、答案、解析、知识点） | 71 套 |

内容变更后可用 `python scripts/validate_data.py` 校验结构，再重新打包 Java jar：
```bash
cd backend-java && mvn -o -q package -DskipTests
cd .. && docker compose up -d --build
```

## 校验与生成脚本

- `scripts/validate_data.py`：字段、数量、照片文件存在性校验（已纳入 CI）。
- `scripts/enrich_data.py`、`scripts/prepare_v2_data.py`：内容整理与章节/路线补全。
- `scripts/optimize_school_photos.py`：院校照片转 WebP 压缩。
- `scripts/backup.sh`：MySQL 与 Redis 备份。

## 数据来源与声明

- **真题与课程**：公开考研资料与公开 B 站课程目录整理，仅用于学习交流；课程版权归原作者/平台。
- **院校分数线**：当前为公开信息与演示性整理数据，**不是全部院校的官方历年录取平均分**；不同学院/方向差异较大，请以各校研究生院官网当年公告为准。
- **院校照片**：通过公开图片搜索抓取并本地压缩为 WebP，仅作界面示意，版权归原作者/学校所有；正式对外上线前建议替换为有授权素材。
- **词库**：常用释义通过公开在线词典接口按需查询并缓存；文中释义来自真题阅读词汇数据。
- **AI 回答**：由免费/官方模型通道或本地教研知识引擎生成，仅供备考参考，不构成正式报考/学术依据。

## 数据一致性

- 用户账号、错题本、笔记、生词、做题记录、内容覆盖与审计日志写入 MySQL 持久化，同时以 Redis 作为在线热数据（AOF 持久化）；读取优先 Redis，缺失时从 MySQL 回源并回填。
- MySQL 不可用时系统降级到 Redis-only 并记录告警，写操作进入 `sync:outbox` 补偿队列；后台任务自动重放（乱序保护 + 容量上限），超过重试上限进入死信 `sync:dead`，可在管理端手动触发补偿。
