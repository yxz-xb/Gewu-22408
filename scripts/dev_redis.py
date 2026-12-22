# -*- coding: utf-8 -*-
"""本地开发用 Redis 协议兼容服务（基于 fakeredis 的 TcpFakeServer）。

仅用于没有 Docker / Redis 时的本地联调与演示；生产或正式环境请使用真实 Redis 7。
用法：python scripts/dev_redis.py [port]
"""
import sys

from fakeredis import TcpFakeServer

port = int(sys.argv[1]) if len(sys.argv) > 1 else 6379
server = TcpFakeServer(("127.0.0.1", port))
print(f"[dev_redis] fakeredis TCP server listening on 127.0.0.1:{port}", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    server.server_close()
