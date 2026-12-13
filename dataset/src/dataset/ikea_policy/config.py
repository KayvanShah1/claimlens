import os
from pathlib import Path

from pydantic import BaseModel, Field, SecretStr

from claimlens.settings import ReferenceSettings


def available_cpu_count() -> int:
    """Use CPUs available to this process, falling back to the system count."""
    return os.process_cpu_count() or os.cpu_count() or 1


class HTMLConfig(BaseModel):
    chrome_selector: str = (
        "script, style, noscript, svg, nav, footer, [role=navigation], "
        "[role=contentinfo], .ap-container, #onetrust-banner-sdk, #onetrust-pc-sdk"
    )
    faq_click_timeout_ms: int = Field(default=5_000, gt=0)


class DatasetConfig(ReferenceSettings):
    # Acquisition paths; reference and model paths are inherited.
    sources_path: Path = Field(default_factory=lambda data: data["dataset_dir"] / "sources.json")
    raw_dir: Path = Field(default_factory=lambda data: data["dataset_dir"] / "raw")
    markdown_dir: Path = Field(default_factory=lambda data: data["dataset_dir"] / "markdown")

    html: HTMLConfig = Field(default_factory=HTMLConfig)

    # Firecrawl discovery
    firecrawl_api_key: SecretStr = Field(min_length=1)
    base_url: str = "https://www.ikea.com/us/en/customer-service/"
    map_queries: tuple[str | None, ...] = (
        None,
        "faq",
        "knowledge/articles",
        "returns-claims",
        "services",
        "terms-conditions",
    )
    map_limit: int = 300
    max_depth: int = Field(default=3, ge=0)
    max_sources: int = Field(default=300, ge=1)

    # Playwright acquisition
    headless: bool = True
    max_concurrency: int = Field(default_factory=available_cpu_count, ge=1)
    request_delay: float = Field(default=1.5, ge=1)
    render_wait_seconds: float = Field(default=3.0, ge=0)
    timeout_ms: int = Field(default=60_000, gt=0)

    def model_post_init(self, __context, /) -> None:
        """Ensure dataset directories exist on startup."""
        super().model_post_init(__context)
        for path in (
            self.dataset_dir,
            self.sources_path.parent,
            self.documents_path.parent,
            self.raw_dir,
            self.markdown_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    from cl_utils.logger import get_logger
    from rich.pretty import pretty_repr

    logger = get_logger("dataset.config")
    settings = DatasetConfig()
    logger.info(f"Project Root Detected: {settings.project_root}")
    logger.info(pretty_repr(settings.model_dump(exclude={"firecrawl_api_key"})))
