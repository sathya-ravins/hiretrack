from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The API connects as a role that row-level security applies to; migrations
    # run as the schema owner, which it does not.
    database_url: str = "postgresql+psycopg://hiretrack_api:local-dev-only@127.0.0.1:5433/hiretrack"
    migration_database_url: str = (
        "postgresql+psycopg://hiretrack_owner:local-dev-only@127.0.0.1:5433/hiretrack"
    )
    # Shared with the web app, which signs a short-lived token per request. Left
    # empty, every authenticated request is refused.
    api_token_secret: str = ""
    auth_audience: str = "hiretrack-api"
    llm_backend: str = "fake"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b-instruct"


@lru_cache
def get_settings() -> Settings:
    return Settings()
