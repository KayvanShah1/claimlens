"""Acquire rendered HTML concurrently with Playwright."""

import argparse
import asyncio
import hashlib
from datetime import UTC, datetime

from playwright.async_api import Browser, async_playwright

from .config import DatasetConfig
from .crawler import normalize_url, read_sources
from .models import DownloadMetadata, SourceRecord


def is_downloaded(source: SourceRecord, config: DatasetConfig) -> bool:
    doc_id = source.document_id
    return (config.raw_dir / f"{doc_id}.html").is_file() and (config.raw_dir / f"{doc_id}.json").is_file()


async def download_page(browser: Browser, source: SourceRecord, config: DatasetConfig) -> None:
    url = normalize_url(source.url, config.base_url)
    if url is None:
        raise ValueError(f"Out-of-scope URL: {source.url}")
    page = await browser.new_page()
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=config.timeout_ms)
        if response is None or not response.ok:
            raise RuntimeError(f"Download failed: {url} ({response.status if response else 'no response'})")
        if normalize_url(page.url, config.base_url) is None:
            raise RuntimeError(f"Unexpected redirect: {page.url}")

        main = page.locator("main, [role=main]").first
        await main.wait_for(timeout=config.timeout_ms)
        # Expand visible FAQ controls and retain their rendered answer panels.
        for button in await main.locator("button[aria-expanded][aria-controls]").all():
            if await button.is_visible() and await button.get_attribute("aria-expanded") == "false":
                await button.click(timeout=5_000)

        data = (await page.content()).encode("utf-8")
        doc_id = source.document_id
        (config.raw_dir / f"{doc_id}.html").write_bytes(data)
        record = DownloadMetadata(
            **source.model_dump(exclude_unset=True),
            final_url=page.url,
            http_status=response.status,
            retrieved_at=datetime.now(UTC),
            rendered=True,
            sha256=hashlib.sha256(data).hexdigest(),
        )
        (config.raw_dir / f"{doc_id}.json").write_text(
            record.model_dump_json(indent=2, exclude_unset=True), encoding="utf-8"
        )
        print(f"Downloaded {doc_id}")
    finally:
        await page.close()


async def download_sources(config: DatasetConfig, sources: list[SourceRecord], *, force: bool = False) -> None:
    """Render bounded batches of pages; reuse existing HTML/metadata pairs."""
    pending = [source for source in sources if force or not is_downloaded(source, config)]
    if not pending:
        return

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            # A batch is a simple concurrency bound; do not start another batch after an error.
            for offset in range(0, len(pending), config.max_concurrency):
                batch = pending[offset : offset + config.max_concurrency]
                results = await asyncio.gather(
                    *(download_page(browser, source, config) for source in batch),
                    return_exceptions=True,
                )
                for result in results:
                    if isinstance(result, BaseException):
                        raise result
                if offset + config.max_concurrency < len(pending):
                    await asyncio.sleep(config.request_delay)
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="Download one document")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    config = DatasetConfig()
    sources = [s for s in read_sources(config) if not args.id or s.document_id == args.id][: args.limit]
    asyncio.run(download_sources(config, sources, force=args.force))


if __name__ == "__main__":
    main()
