"""Dataset settings loaded from the existing .env file."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from .paths import PROJECT_ROOT


class DatasetConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", PROJECT_ROOT / "dataset" / ".env"),
        extra="ignore",
    )

    firecrawl_api_key: SecretStr | None = None
    base_url: str = "https://www.ikea.com/us/en/customer-service/"
    map_queries: tuple[str | None, ...] = (
        None, "faq", "knowledge/articles", "returns-claims", "services", "terms-conditions",
    )
    map_limit: int = 300
    request_delay: float = 1.5
    timeout_ms: int = 60_000
