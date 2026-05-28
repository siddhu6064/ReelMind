from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────────────────────────
    environment: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "ReelMind"
    api_version: str = "v1"
    debug: bool = False

    # ── MongoDB ───────────────────────────────────────────────────────────────
    mongodb_url: str
    mongodb_db_name: str = "reelmind"

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379"

    # ── Clerk Auth ────────────────────────────────────────────────────────────
    clerk_secret_key: str
    clerk_publishable_key: str
    clerk_webhook_secret: str = ""

    # ── OpenAI ────────────────────────────────────────────────────────────────
    openai_api_key: str
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_max_tokens: int = 4096

    # ── Cloudflare R2 ─────────────────────────────────────────────────────────
    cloudflare_r2_account_id: str
    cloudflare_r2_access_key_id: str
    cloudflare_r2_secret_access_key: str
    cloudflare_r2_bucket_name: str = "reelmind-thumbnails"
    cloudflare_r2_public_url: str

    # ── Stripe ────────────────────────────────────────────────────────────────
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_pro_price_id: str
    stripe_portal_return_url: str = "https://app.reelmind.app/settings"

    # ── Notion ────────────────────────────────────────────────────────────────
    notion_client_id: str
    notion_client_secret: str
    notion_redirect_uri: str

    # ── Sentry ────────────────────────────────────────────────────────────────
    sentry_dsn: str = ""
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.1

    # ── YouTube ───────────────────────────────────────────────────────────────
    youtube_data_api_key: str = ""

    # ── Rate Limits ───────────────────────────────────────────────────────────
    rate_limit_free_rpm: int = 100
    rate_limit_pro_rpm: int = 500

    # ── Free Tier ─────────────────────────────────────────────────────────────
    free_tier_notes_per_month: int = Field(default=10)
    free_tier_max_collections: int = Field(default=3)

    # ── CORS ──────────────────────────────────────────────────────────────────
    allowed_origins: list[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:5173",
            "https://app.reelmind.app",
        ]
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_test(self) -> bool:
        return self.environment == "test"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def r2_endpoint_url(self) -> str:
        return f"https://{self.cloudflare_r2_account_id}.r2.cloudflarestorage.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
