"""Reference pattern for project settings with provider-aware LLM config resolution."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_api_key: str | None
    llm_model_name: str
    llm_base_url: str | None
    llm_timeout: float
    mysql_host: str
    mysql_port: int
    mysql_user: str
    mysql_password: str
    mysql_database: str
    mysql_echo: bool
    storage_dir: str

    @property
    def mysql_url(self) -> str:
        return (
            "mysql+pymysql://"
            f"{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )


def get_settings() -> Settings:
    provider = os.getenv("LLM_PROVIDER", "qwen").lower()
    api_key = os.getenv("LLM_API_KEY")
    model_name = os.getenv("LLM_MODEL_NAME")
    base_url = os.getenv("LLM_BASE_URL")
    timeout = os.getenv("LLM_TIMEOUT")

    if provider == "deepseek":
        api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        model_name = model_name or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        base_url = base_url or os.getenv("DEEPSEEK_BASE_URL")
        timeout = timeout or os.getenv("DEEPSEEK_TIMEOUT", "90")
    elif provider == "qwen":
        api_key = api_key or os.getenv("QWEN_API_KEY")
        model_name = model_name or os.getenv("QWEN_MODEL", "qwen3.5-plus")
        base_url = base_url or os.getenv(
            "QWEN_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        timeout = timeout or os.getenv("QWEN_TIMEOUT", "90")

    project_root = Path(__file__).resolve().parents[1]

    return Settings(
        llm_provider=provider,
        llm_api_key=api_key,
        llm_model_name=model_name or "qwen3.5-plus",
        llm_base_url=base_url,
        llm_timeout=float(timeout or "90"),
        mysql_host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
        mysql_user=os.getenv("MYSQL_USER", "root"),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        mysql_database=os.getenv("MYSQL_DATABASE", "app_db"),
        mysql_echo=os.getenv("MYSQL_ECHO", "false").lower() == "true",
        storage_dir=os.getenv("STORAGE_DIR", str(project_root / "storage")),
    )
