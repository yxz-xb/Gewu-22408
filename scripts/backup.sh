#!/usr/bin/env bash
# 备份 MySQL 与 Redis 数据到 backups/<时间戳>/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a
OUT="$ROOT/backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
docker exec 22408-mysql sh -c "exec mysqldump -uroot -p'$MYSQL_ROOT_PASSWORD' --single-transaction --routines --triggers '$MYSQL_DATABASE'" 2>/dev/null | gzip > "$OUT/mysql.sql.gz"
docker exec 22408-redis redis-cli -a "$REDIS_PASSWORD" --no-auth-warning BGSAVE >/dev/null 2>&1 || true
sleep 1
docker cp 22408-redis:/data/dump.rdb "$OUT/redis.rdb" 2>/dev/null || true
echo "backup saved to $OUT"
