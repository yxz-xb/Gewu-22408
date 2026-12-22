# -*- coding: utf-8 -*-
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.java_base_url = os.getenv("JAVA_BASE_URL", "http://localhost:8080").rstrip("/")
        self.internal_key = os.getenv("INTERNAL_API_KEY", "yantu-internal-key")
        self.jwt_secret = os.getenv("JWT_SECRET", "yantu-22408-dev-secret-change-me")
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

        # MySQL：未配置 MYSQL_HOST 时自动退回仅 Redis（本地快速预览）；Docker 部署默认开启
        self.mysql_host = os.getenv("MYSQL_HOST", "").strip()
        self.mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
        self.mysql_user = os.getenv("MYSQL_USER", "root")
        self.mysql_password = os.getenv("MYSQL_PASSWORD", "")
        self.mysql_database = os.getenv("MYSQL_DATABASE", "yantu22408")
        self.mysql_enabled = bool(self.mysql_host) and _env_bool("MYSQL_ENABLED", True)

        self.log_level = os.getenv("LOG_LEVEL", "INFO").upper()
        self.allow_demo_login = _env_bool("ALLOW_DEMO_LOGIN", True)

        raw_cors = os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173")
        self.cors_origins = [x.strip() for x in raw_cors.split(",") if x.strip()]

        self.demo_email = "demo@22408.cn"
        self.demo_student_id = "202422408"
        self.demo_school = "格物大学"
        self.demo_password = "22408"
        self.demo_uid = "u_demo22408"


settings = Settings()
