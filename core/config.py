"""Configuration management using Pydantic Settings."""

from pathlib import Path
from typing import Literal

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Config(BaseSettings):
    """Application configuration loaded from environment variables and .env file."""

    model_config = ConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    # LLM Configuration
    anthropic_api_key: str
    llm_model: str = "claude-haiku-4-5-20251001"
    llm_provider: Literal["anthropic"] = "anthropic"

    # Sandbox Configuration
    sandbox_memory_mb: int = 256
    sandbox_cpus: float = 0.5
    sandbox_timeout_sec: int = 10
    sandbox_network: Literal["none", "bridge"] = "none"

    # Cache Configuration
    cache_dir: Path = Path("./cache")
    cache_db_path: Path = Path("./cache/results.db")

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_log_level: str = "info"

    # Execution Configuration
    docker_remove_after_run: bool = True
    sandbox_read_only: bool = True

    def __init__(self, **data):
        super().__init__(**data)
        # Ensure cache directory exists
        self.cache_dir.mkdir(parents=True, exist_ok=True)


# Global config instance
def get_config() -> Config:
    """Get the global config instance."""
    return Config()
