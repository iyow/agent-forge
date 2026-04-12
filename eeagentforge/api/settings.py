"""Application settings via pydantic-settings (D-14 from 06-CONTEXT.md)."""
from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    agents_dir: str = "agents"
    checkpoints_db_path: str = ".checkpoints/agents.db"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
