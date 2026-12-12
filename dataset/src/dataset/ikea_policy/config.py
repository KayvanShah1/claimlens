import os
from pathlib import Path

from cl_utils.settings import PROJECT_ROOT, BaseProjectSettings
from pydantic import Field, SecretStr


def available_cpu_count() -> int:
    """Use CPUs available to this process, falling back to the system count."""
    return os.process_cpu_count() or os.cpu_count() or 1


class DatasetConfig(BaseProjectSettings):
    # Workspace paths
    project_root: Path = PROJECT_ROOT
    data_dir: Path = Field(default_factory=lambda data: data["project_root"] / "data" / "ikea_policy")
    sources_path: Path = Field(default_factory=lambda data: data["data_dir"] / "sources.json")
    raw_dir: Path = Field(default_factory=lambda data: data["data_dir"] / "raw")
    markdown_dir: Path = Field(default_factory=lambda data: data["data_dir"] / "markdown")

    documents_path: Path = Field(default_factory=lambda data: data["data_dir"] / "documents.json")

    # Firecrawl discovery
    firecrawl_api_key: SecretStr | None = None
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
        for path in (self.data_dir, self.sources_path.parent, self.raw_dir, self.markdown_dir):
            path.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    from cl_utils.logger import get_logger
    from rich.pretty import pretty_repr

    logger = get_logger("dataset.config")
    settings = DatasetConfig()
    logger.info(f"Project Root Detected: {settings.project_root}")
    logger.info(pretty_repr(settings.model_dump(exclude={"firecrawl_api_key"})))
