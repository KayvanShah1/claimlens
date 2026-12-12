"""Discover URLs and build the source manifest with Firecrawl Map."""
import argparse
import json
from urllib.parse import urlsplit, urlunsplit

from firecrawl import Firecrawl

from .config import DatasetConfig
from .paths import SOURCES, initialize


def normalize_url(url: str, base_url: str) -> str | None:
    parts, base = urlsplit(url), urlsplit(base_url)
    root, path = base.path.rstrip("/"), parts.path.rstrip("/")
    if parts.scheme != "https" or parts.netloc != base.netloc:
        return None
    if path != root and not path.startswith(root + "/"):
        return None
    if not path.endswith(".html"):
        path += "/"
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def merge_sources(rows: list[dict], links: list[dict], base_url: str) -> list[dict]:
    sources = {normalize_url(row["url"], base_url): row for row in rows}
    number = max((int(row["document_id"].split("-")[-1]) for row in rows), default=0)
    for link in links:
        url = normalize_url(link["url"], base_url)
        if url is None or url in sources:
            continue
        number += 1
        sources[url] = {
            **link,
            "document_id": f"IKEA-US-{number:03d}",
            "url": url,
        }
    return list(sources.values())


def discover(config: DatasetConfig) -> list[dict]:
    if config.firecrawl_api_key is None:
        raise ValueError("Set FIRECRAWL_API_KEY in .env")
    client = Firecrawl(api_key=config.firecrawl_api_key.get_secret_value())
    links = []
    for query in config.map_queries:
        result = client.map(
            config.base_url, search=query, limit=config.map_limit,
            sitemap="include", include_subdomains=False, ignore_query_parameters=True,
        )
        links.extend({
            **link.model_dump(mode="json"),
            "discovery_query": query,
        } for link in result.links)
    return links


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    config = DatasetConfig()
    initialize()
    rows = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else []
    rows = merge_sources(rows, discover(config), config.base_url)
    SOURCES.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(rows)} sources: {SOURCES}")


if __name__ == "__main__":
    main()
