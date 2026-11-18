from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    data_dir: Path = BASE_DIR / "data"
    max_records: int = 100
    keep_records: int = 20
    log_level: str = "INFO"


settings = Settings()
