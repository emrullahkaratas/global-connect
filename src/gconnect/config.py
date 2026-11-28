"""Uygulama ayarları. Tüm değerler env'den (GC_ öneki) gelir."""

from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GC_", env_file=".env", extra="ignore")

    sandbox_base_url: str = "https://sandbox.example.invalid"
    api_key: str = Field(default="", repr=False)
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"

    llm_base_url: str = "https://api.openai.com"
    llm_api_key: str = Field(default="", repr=False)

    db_path: str = "data/state.db"
    http_timeout_s: float = 20.0
    http_max_retries: int = 4

    @property
    def sandbox_host(self) -> str:
        return (urlparse(self.sandbox_base_url).hostname or "").lower()

    @property
    def allowed_hosts(self) -> frozenset[str]:
        """Kırmızı çizgi: sadece sandbox + LLM sağlayıcısı."""
        llm_host = (urlparse(self.llm_base_url).hostname or "").lower()
        return frozenset(h for h in (self.sandbox_host, llm_host) if h)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
