"""Settings, read from environment variables and the private .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    data_dir: Path = Field(Path(r"D:\travel-agent-data"), validation_alias="TRA_DATA_DIR")
    gemini_api_key: SecretStr | None = Field(None, validation_alias="GEMINI_API_KEY")
    groq_api_key: SecretStr | None = Field(None, validation_alias="GROQ_API_KEY")
    tavily_api_key: SecretStr | None = Field(None, validation_alias="TAVILY_API_KEY")
    cloudflare_account_id: SecretStr | None = Field(None, validation_alias="CLOUDFLARE_ACCOUNT_ID")
    cloudflare_api_token: SecretStr | None = Field(None, validation_alias="CLOUDFLARE_API_TOKEN")

    @field_validator(
        "gemini_api_key",
        "groq_api_key",
        "tavily_api_key",
        "cloudflare_account_id",
        "cloudflare_api_token",
        mode="before",
    )
    @classmethod
    def blank_is_missing(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "travel.sqlite"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "hf-cache"

    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
