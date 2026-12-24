"""Application settings read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./job_match.db")
    app_name: str = "Job Match API"
    max_page_size: int = 50


settings = Settings()
