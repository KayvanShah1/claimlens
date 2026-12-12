"""Acquire rendered HTML concurrently with Playwright."""

import asyncio
import hashlib
from collections.abc import Callable
from datetime import UTC, datetime

from cl_utils.logger import get_logger
from playwright.async_api import Browser, async_playwright

from .config import DatasetConfig
from .crawler import normalize_url
from .models import DownloadMetadata, SourceRecord

logger = get_logger(__name__)


def is_downloaded(source: SourceRecord, config: DatasetConfig) -> bool:
    doc_id = source.document_id
    return (config.raw_dir / f"{doc_id}.html").is_file() and (config.raw_dir / f"{doc_id}.json").is_file()


async def download_page(browser: Browser, source: SourceRecord, config: DatasetConfig) -> None:
    url = normalize_url(source.url, config.base_url)
    if url is None:
        raise ValueError(f"Out-of-scope URL: {source.url}")
    logger.debug("Rendering %s: %s", source.document_id, url)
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
        logger.debug("Downloaded %s", doc_id)
    finally:
        await page.close()


async def download_sources(
    config: DatasetConfig,
    sources: list[SourceRecord],
    *,
    force: bool = False,
    on_progress: Callable[[int], None] | None = None,
) -> None:
    """Render bounded batches of pages; reuse existing HTML/metadata pairs."""
    pending = [source for source in sources if force or not is_downloaded(source, config)]
    cached = len(sources) - len(pending)
    logger.info("Download batch: %d pending, %d cached", len(pending), cached)
    if on_progress is not None:
        on_progress(cached)
    if not pending:
        return

    async def render(source: SourceRecord) -> None:
        await download_page(browser, source, config)
        if on_progress is not None:
            on_progress(1)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=config.headless)
        try:
            # A batch is a simple concurrency bound; do not start another batch after an error.
            for offset in range(0, len(pending), config.max_concurrency):
                batch = pending[offset : offset + config.max_concurrency]
                results = await asyncio.gather(
                    *(render(source) for source in batch),
                    return_exceptions=True,
                )
                for source, result in zip(batch, results):
                    if isinstance(result, BaseException):
                        logger.error("Download failed for %s: %s", source.document_id, result)
                        raise result
                if offset + config.max_concurrency < len(pending):
                    await asyncio.sleep(config.request_delay)
        finally:
            await browser.close()

    logger.info("Acquired %d pages (%d downloaded, %d cached)", len(sources), len(pending), cached)
