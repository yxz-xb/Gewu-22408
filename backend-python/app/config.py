# -*- coding: utf-8 -*-
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# 仅用于本地开发的兜底密钥；生产模式（APP_ENV=production）下使用它会拒绝启动
JWT_SECRET_DEFAULT = "yantu-22408-dev-secret-change-me"
INTERNAL_KEY_DEFAULT = "yantu-internal-key"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        # development（默认）| production：生产模式会在启动时校验密钥、关闭接口文档与演示降级
        self.app_env = os.getenv("APP_ENV", "development").strip().lower()
        self.is_production = self.app_env == "production"

        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.java_base_url = os.getenv("JAVA_BASE_URL", "http://localhost:8080").rstrip("/")
        self.internal_key = os.getenv("INTERNAL_API_KEY", INTERNAL_KEY_DEFAULT)
        self.jwt_secret = os.getenv("JWT_SECRET", JWT_SECRET_DEFAULT)
        self.jwt_expire_hours = int(os.getenv("JWT_EXPIRE_HOURS", "168"))
        static_env = os.getenv("STATIC_DIR")
        self.static_dir = Path(static_env) if static_env else (BASE_DIR.parent / "frontend" / "dist")
        self.seed_demo = _env_bool("SEED_DEMO", True)
        self.llm_api_key = os.getenv("LLM_API_KEY", "").strip()
        self.llm_base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.llm_model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.llm_api_format = os.getenv("LLM_API_FORMAT", "").strip().lower()
        self.llm_max_tokens = int(os.getenv("LLM_MAX_TOKENS", "2048"))
        # 自动识别 Anthropic 兼容协议（例如千问 MaaS /apps/anthropic）
        self.llm_use_anthropic = self.llm_api_format == "anthropic" or (
            not self.llm_api_format and ("/anthropic" in self.llm_base_url or self.llm_base_url.endswith("/messages"))
        )
        # 免费大模型：无需密钥的 OpenAI 兼容接口（默认 Pollinations 文本接口）
        self.free_llm_enabled = _env_bool("FREE_LLM_ENABLED", True)
        self.free_llm_base_url = os.getenv("FREE_LLM_BASE_URL", "https://text.pollinations.ai/openai").rstrip("/")
        self.free_llm_model = os.getenv("FREE_LLM_MODEL", "openai")
        # 可选：官方免费额度 API Key（豆包方舟 / 阿里云百炼千问），配置后优先使用
        self.ark_api_key = os.getenv("ARK_API_KEY", "").strip()
        self.ark_model = os.getenv("ARK_MODEL", "doubao-1-5-lite-32k-250115")
        self.dashscope_api_key = os.getenv("DASHSCOPE_API_KEY", "").strip()
        self.dashscope_model = os.getenv("DASHSCOPE_MODEL", "qwen-plus")

        # 向量检索：可插拔 Embedding（auto 时配置了 EMBEDDING_BASE_URL + EMBEDDING_API_KEY 走远程 API，否则本地特征哈希）
        self.embedding_provider = os.getenv("EMBEDDING_PROVIDER", "auto").strip().lower()
        self.embedding_base_url = os.getenv("EMBEDDING_BASE_URL", "").strip().rstrip("/")
        self.embedding_api_key = os.getenv("EMBEDDING_API_KEY", "").strip()
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip()
        self.embedding_timeout = float(os.getenv("EMBEDDING_TIMEOUT_SECONDS", "8"))
        self.embedding_batch_size = max(1, int(os.getenv("EMBEDDING_BATCH_SIZE", "32")))
        # 混合检索：vector 分数与词法覆盖分数的权重（alpha 越大越偏语义向量），以及是否启用启发式重排
        self.rag_hybrid_alpha = min(1.0, max(0.0, float(os.getenv("RAG_HYBRID_ALPHA", "0.65"))))
        self.rag_rerank = _env_bool("RAG_RERANK", True)
        # AI 内容安全：输入/输出审核与提示词注入检测（默认开启，可按需关闭）
        self.ai_content_moderation = _env_bool("AI_CONTENT_MODERATION", True)

        # MySQL：未配置 MYSQL_HOST 时自动退回仅 Redis（本地快速预览）；Docker 部署默认开启
        self.mysql_host = os.getenv("MYSQL_HOST", "").strip()
        self.mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
        self.mysql_user = os.getenv("MYSQL_USER", "root")
        self.mysql_password = os.getenv("MYSQL_PASSWORD", "")
        self.mysql_database = os.getenv("MYSQL_DATABASE", "yantu22408")
        self.mysql_enabled = bool(self.mysql_host) and _env_bool("MYSQL_ENABLED", True)

        self.log_level = os.getenv("LOG_LEVEL", "INFO").upper()
        self.allow_demo_login = _env_bool("ALLOW_DEMO_LOGIN", True)
        # MySQL 补偿同步：后台重放间隔（秒）、单条操作最大重试次数、队列长度上限
        self.sync_interval_seconds = float(os.getenv("SYNC_INTERVAL_SECONDS", "10"))
        self.outbox_max_retries = int(os.getenv("OUTBOX_MAX_RETRIES", "5"))
        self.outbox_max_size = int(os.getenv("OUTBOX_MAX_SIZE", "2000"))

        raw_cors = os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173")
        self.cors_origins = [x.strip() for x in raw_cors.split(",") if x.strip()]

        # 反向代理：只有直连对端是可信代理（逗号分隔 IP）时才解析 X-Forwarded-For，否则可被伪造绕过限流
        self.trust_proxy = _env_bool("TRUST_PROXY", False)
        self.trusted_proxies = {x.strip() for x in os.getenv("TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if x.strip()}
        # 请求体大小上限（字节）
        self.max_body_bytes = int(os.getenv("MAX_BODY_BYTES", str(256 * 1024)))

        # 管理员引导账号：启动时仅当账号不存在才创建；管理员只能经此或 `python -m app.create_admin` 产生
        self.admin_username = os.getenv("ADMIN_USERNAME", "").strip()
        self.admin_password = os.getenv("ADMIN_PASSWORD", "")
        self.admin_name = os.getenv("ADMIN_NAME", "管理员").strip() or "管理员"

        # 微信小程序登录：AppID / AppSecret 用于 jscode2session；WX_DEV_MODE 仅限开发环境
        self.wx_appid = os.getenv("WX_APPID", "").strip()
        self.wx_secret = os.getenv("WX_SECRET", "").strip()
        self.wx_dev_mode = _env_bool("WX_DEV_MODE", False)

        self.demo_email = "demo@22408.cn"
        self.demo_student_id = "202422408"
        self.demo_school = "格物大学"
        self.demo_password = "22408"
        self.demo_uid = "u_demo22408"

    @property
    def wx_login_enabled(self) -> bool:
        return bool(self.wx_appid and self.wx_secret) or (self.wx_dev_mode and not self.is_production)

    def production_problems(self) -> list[str]:
        """生产模式下的不安全配置，非空则拒绝启动。"""
        problems = []
        if self.jwt_secret == JWT_SECRET_DEFAULT or len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET 必须设置为至少 32 位的随机字符串，不能使用默认值")
        if self.internal_key == INTERNAL_KEY_DEFAULT or len(self.internal_key) < 16:
            problems.append("INTERNAL_API_KEY 必须设置为至少 16 位的随机字符串，不能使用默认值")
        if self.admin_password and len(self.admin_password) < 8:
            problems.append("ADMIN_PASSWORD 至少 8 位（弱密码只允许在开发环境使用）")
        if self.wx_dev_mode:
            problems.append("生产环境必须关闭 WX_DEV_MODE")
        if bool(self.wx_appid) != bool(self.wx_secret):
            problems.append("WX_APPID 与 WX_SECRET 需要同时配置")
        if self.allow_demo_login or self.seed_demo:
            problems.append("生产环境必须设置 ALLOW_DEMO_LOGIN=false 且 SEED_DEMO=false")
        return problems


settings = Settings()
