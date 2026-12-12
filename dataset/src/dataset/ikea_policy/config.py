"""Dataset settings and workspace paths."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def find_project_root(markers: tuple[str, ...] = (".git", ".env")) -> Path:
    """Find the workspace root without relying on fixed parent indexes."""
    current = Path(__file__).resolve().parent

    for parent in [current, *current.parents]:
        if any((parent / marker).exists() for marker in markers):
            return parent

    return current.parent


PROJECT_ROOT = find_project_root()


class DatasetConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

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
    max_concurrency: int = Field(default=5, ge=1)
    request_delay: float = Field(default=1.5, ge=1)
    timeout_ms: int = 60_000

    def model_post_init(self, __context, /) -> None:
        """Ensure dataset directories exist on startup."""
        for path in (self.data_dir, self.sources_path.parent, self.raw_dir, self.markdown_dir):
            path.mkdir(parents=True, exist_ok=True)

    def project_relative_path(self, path: Path) -> str:
        """Return workspace-relative paths, keeping external paths absolute."""
        try:
            return str(path.relative_to(self.project_root))
        except ValueError:
            return str(path)

    def model_dump(self, **kwargs):
        """Make absolute workspace paths relative for clean logging."""
        dump = super().model_dump(**kwargs)

        for key in dump:
            value = getattr(self, key)
            if isinstance(value, Path) and value.is_absolute():
                dump[key] = self.project_relative_path(value)

        return dump


if __name__ == "__main__":
    from pprint import pprint

    settings = DatasetConfig()
    print(f"Project Root Detected: {settings.project_root}")
    pprint(settings.model_dump())
