"""Reproduce Firecrawl map discovery and extend it with links from local snapshots."""
import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile

import requests
from bs4 import BeautifulSoup

from .config import BASE_URL, MAP_LIMIT, MAP_QUERIES, TIMEOUT, normalize_url
from .paths import SOURCES, initialize


def load_sources(path: Path) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    ids, urls = set(), set()
    for row in rows:
        doc_id = row["document_id"]
        url = normalize_url(row["url"])
        if not re.fullmatch(r"IKEA-US-\d+", doc_id) or doc_id in ids or url in urls:
            raise ValueError(f"Invalid or duplicate source: {doc_id}")
        ids.add(doc_id)
        urls.add(url)
    return rows


def map_links():
    """The original inventory used Firecrawl Map, not a full page crawler."""
    key = os.environ["FIRECRAWL_API_KEY"]
    for query in MAP_QUERIES:
        payload = {"url": BASE_URL, "limit": MAP_LIMIT, "sitemap": "include",
                   "includeSubdomains": False, "ignoreQueryParameters": True}
        if query:
            payload["search"] = query
        response = requests.post("https://api.firecrawl.dev/v2/map", json=payload,
                                 headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
        response.raise_for_status()
        result = response.json()
        if not result.get("success"):
            raise RuntimeError(result.get("error", "Firecrawl map failed"))
        for link in result.get("links", []):
            if isinstance(link, str):
                link = {"url": link}
            yield {**link, "source": "Firecrawl URL map", "discovery_query": query}


def nested_links(archive: Path, rows: list[dict]):
    """Discover nested support links without making additional network requests."""
    by_id = {row["document_id"]: row["url"] for row in rows}
    with ZipFile(archive) as zf:
        for name in zf.namelist():
            doc_id = Path(name).stem
            if not name.endswith(".html") or doc_id not in by_id:
                continue
            soup = BeautifulSoup(zf.read(name), "html.parser")
            main = soup.select_one("main, [role=main]")
            if main is None:
                continue
            for link in main.select("a[href]"):
                yield {"url": urljoin(by_id[doc_id], link["href"]),
                       "title": link.get_text(" ", strip=True),
                       "source": "nested support link", "parent_document_id": doc_id}


def merge_sources(rows, discovered):
    seen = {normalize_url(row["url"]): row for row in rows}
    number = max((int(row["document_id"].split("-")[-1]) for row in rows), default=0)
    for item in discovered:
        try:
            url = normalize_url(item["url"])
        except (KeyError, ValueError):
            continue
        if url in seen:
            continue
        number += 1
        path = urlsplit(url).path
        kind = "knowledge_article" if "/knowledge/articles/" in path else "support_page"
        row = {**item, "url": url, "document_id": f"IKEA-US-{number:03}",
               "title": item.get("title") or path.rstrip("/").split("/")[-1],
               "kind": kind, "category": path.split("/")[4] if len(path.split("/")) > 4 and path.split("/")[4] else "general"}
        seen[url] = row
    return list(seen.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=Path, help="Existing sources.json; preserves IDs and metadata")
    parser.add_argument("--map", action="store_true", help="Discover URLs with Firecrawl Map")
    parser.add_argument("--archive", type=Path, help="Discover nested links in an existing HTML ZIP")
    args = parser.parse_args()
    initialize()
    seed = args.seed or SOURCES
    rows = load_sources(seed) if seed.exists() else []
    if args.seed and not seed.exists():
        parser.error(f"Seed file not found: {seed}")
    if args.map:
        rows = merge_sources(rows, map_links())
    if args.archive:
        rows = merge_sources(rows, nested_links(args.archive, rows))
    if not rows:
        parser.error("Provide --seed or --map")
    SOURCES.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(rows)} sources: {SOURCES}")


if __name__ == "__main__":
    main()
