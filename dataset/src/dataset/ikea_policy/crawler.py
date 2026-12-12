"""Discover and deduplicate IKEA customer-service URLs."""

import json
from functools import partial
from pathlib import PurePosixPath
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from cl_utils.logger import get_logger
from firecrawl import Firecrawl
from pydantic import TypeAdapter
from rich.progress import Progress

from .config import DatasetConfig
from .models import DiscoveredLink, SourceRecord

logger = get_logger(__name__)
SOURCE_MANIFEST = TypeAdapter(list[SourceRecord])


def normalize_url(url: str, base_url: str) -> str | None:
    parts, base = urlsplit(url), urlsplit(base_url)
    root, path = base.path.rstrip("/"), parts.path.rstrip("/")
    if parts.scheme != "https" or parts.netloc != base.netloc:
        return None
    if path != root and not path.startswith(root + "/"):
        return None
    suffix = PurePosixPath(path).suffix
    if suffix and suffix != ".html":
        return None
    if not suffix:
        path += "/"
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def merge_sources(rows: list[SourceRecord], links: list[DiscoveredLink], base_url: str) -> list[SourceRecord]:
    """Preserve existing IDs; assign IDs only to previously unseen URLs."""
    sources = {normalize_url(row.url, base_url): row for row in rows}
    number = max((int(row.document_id.split("-")[-1]) for row in rows), default=0)
    for link in links:
        url = normalize_url(link.url, base_url)
        if url is None or url in sources:
            continue
        number += 1
        sources[url] = SourceRecord(
            document_id=f"IKEA-US-{number:03d}",
            url=url,
            **link.model_dump(exclude={"url", "document_id"}, exclude_unset=True),
        )
    return list(sources.values())


def discover(config: DatasetConfig) -> list[DiscoveredLink]:
    """Seed the traversal using Firecrawl Map."""
    if config.firecrawl_api_key is None:
        raise ValueError("Set FIRECRAWL_API_KEY in .env")
    logger.info("Discovering seed URLs with Firecrawl Map")
    client = Firecrawl(api_key=config.firecrawl_api_key.get_secret_value())
    links = [DiscoveredLink(url=config.base_url, source="seed")]
    for query in config.map_queries:
        result = client.map(
            config.base_url,
            search=query,
            limit=config.map_limit,
            sitemap="include",
            include_subdomains=False,
            ignore_query_parameters=True,
        )
        logger.debug("Firecrawl query %r returned %d links", query, len(result.links))
        links.extend(
            DiscoveredLink(
                **link.model_dump(mode="json"),
                source="firecrawl",
                discovery_query=query,
            )
            for link in result.links
        )
    return links


def extract_links(html: bytes, parent_url: str, base_url: str) -> list[DiscoveredLink]:
    """Follow links in main content, including related support articles."""
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("main, [role=main]")
    if main is None:
        return []
    links = []
    for anchor in main.select("a[href]"):
        url = normalize_url(urljoin(parent_url, anchor["href"]), base_url)
        if url is not None:
            links.append(
                DiscoveredLink(
                    url=url,
                    title=anchor.get_text(" ", strip=True),
                    source="nested_link",
                    parent_url=parent_url,
                )
            )
    return links


def read_sources(config: DatasetConfig) -> list[SourceRecord]:
    if not config.sources_path.exists():
        return []
    return SOURCE_MANIFEST.validate_json(config.sources_path.read_bytes())


def save_sources(config: DatasetConfig, rows: list[SourceRecord]) -> None:
    config.sources_path.write_bytes(SOURCE_MANIFEST.dump_json(rows, indent=2, exclude_unset=True) + b"\n")


async def crawl(
    config: DatasetConfig,
    *,
    refresh_map: bool = False,
    progress: Progress | None = None,
) -> list[SourceRecord]:
    """Expand a seed manifest breadth-first, using local HTML wherever possible.

    The original manifest and mapped URLs form depth zero. Each subsequent
    frontier is collected from the preceding frontier's main-content links.
    """
    from .download import download_sources

    rows = read_sources(config)
    if not rows or refresh_map:
        seeds = discover(config)
        merged = merge_sources(rows, seeds, config.base_url)
        rows = merged[: max(config.max_sources, len(rows))]
    else:
        rows = merge_sources(rows, [], config.base_url)

    logger.info("Starting crawl with %d seed sources", len(rows))
    download_task = progress.add_task("Pages acquired", total=len(rows)) if progress is not None else None
    on_progress = partial(progress.advance, download_task) if progress is not None else None
    frontier = rows.copy()
    visited = {normalize_url(row.url, config.base_url) for row in rows}
    for depth in range(config.max_depth + 1):
        if not frontier:
            break
        save_sources(config, rows)
        logger.info("Crawl depth %d: %d sources", depth, len(frontier))
        if progress is not None and download_task is not None:
            progress.update(download_task, total=len(rows), description=f"Pages acquired (depth {depth})")
        await download_sources(config, frontier, on_progress=on_progress)
        if depth == config.max_depth or len(rows) >= config.max_sources:
            break

        links = []
        for row in frontier:
            doc_id = row.document_id
            html = (config.raw_dir / f"{doc_id}.html").read_bytes()
            meta = json.loads((config.raw_dir / f"{doc_id}.json").read_text(encoding="utf-8"))
            parent_url = meta.get("final_url") or row.url
            for link in extract_links(html, parent_url, config.base_url):
                if link.url in visited:
                    continue
                visited.add(link.url)
                links.append(link.model_copy(update={"parent_document_id": doc_id, "depth": depth + 1}))

        merged = merge_sources(rows, links, config.base_url)[: config.max_sources]
        frontier = merged[len(rows) :]
        rows = merged

    save_sources(config, rows)
    if progress is not None and download_task is not None:
        progress.update(download_task, description="Pages acquired")
    logger.info("Crawl complete: %d sources", len(rows))
    return rows
