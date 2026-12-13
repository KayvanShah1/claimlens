import asyncio
import hashlib
from collections import deque
from datetime import UTC, datetime

from cl_utils.logger import get_logger
from playwright.async_api import BrowserContext, async_playwright

from dataset.ikea_policy.acquisition.converter import convert_html
from dataset.ikea_policy.acquisition.crawler import normalize_url
from dataset.ikea_policy.acquisition.models import DownloadMetadata, SourceRecord
from dataset.ikea_policy.config import DatasetConfig

logger = get_logger(__name__)


def is_downloaded(source: SourceRecord, config: DatasetConfig) -> bool:
    doc_id = source.document_id
    html_path = config.raw_dir / f"{doc_id}.html"
    if not html_path.is_file() or not (config.raw_dir / f"{doc_id}.json").is_file():
        return False
    try:
        convert_html(html_path.read_bytes(), config=config.html)
    except ValueError:
        logger.warning("Reacquiring %s: cached HTML has no substantive content", doc_id)
        return False
    return True


async def download_page(context: BrowserContext, source: SourceRecord, config: DatasetConfig) -> None:
    url = normalize_url(source.url, config.base_url)
    if url is None:
        raise ValueError(f"Out-of-scope URL: {source.url}")
    logger.debug("Rendering %s: %s", source.document_id, url)
    page = await context.new_page()
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=config.timeout_ms)
        if response is None or not response.ok:
            raise RuntimeError(f"Download failed: {url} ({response.status if response else 'no response'})")
        if normalize_url(page.url, config.base_url) is None:
            raise RuntimeError(f"Unexpected redirect: {page.url}")

        main = page.locator("main, [role=main]").first
        await main.wait_for(timeout=config.timeout_ms)
        await asyncio.sleep(config.render_wait_seconds)
        await page.wait_for_function(
            """chromeSelector => {
                const main = document.querySelector('main, [role=main]');
                if (!main) return false;
                const loading = Array.from(main.querySelectorAll('.skeleton, [aria-busy="true"]'))
                    .some(node => node.getClientRects().length && getComputedStyle(node).visibility !== 'hidden');
                const body = (main.querySelector('.document') || main).cloneNode(true);
                body.querySelectorAll(chromeSelector + ', h1, h2, h3, h4, h5, h6').forEach(node => node.remove());
                return !loading && Boolean(body.textContent.trim());
            }""",
            arg=config.html.chrome_selector,
            timeout=config.timeout_ms,
        )
        # Expand visible FAQ controls and retain their rendered answer panels.
        for button in await main.locator("button[aria-expanded][aria-controls]").all():
            if await button.is_visible() and await button.get_attribute("aria-expanded") == "false":
                await button.click(timeout=config.html.faq_click_timeout_ms)
                panel_id = await button.get_attribute("aria-controls")
                await page.locator(f'[id="{panel_id}"]').wait_for(state="visible", timeout=config.timeout_ms)

        body_html = await page.locator("body").evaluate(
            """body => {
                const snapshot = body.cloneNode(true);
                snapshot.querySelectorAll('script, style, link[rel~="stylesheet" i]').forEach(node => node.remove());
                return snapshot.innerHTML;
            }"""
        )
        data = f'<!doctype html>\n<meta charset="utf-8">\n<body>{body_html}</body>\n'.encode()
        doc_id = source.document_id
        convert_html(data, config=config.html)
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
) -> None:
    """Run a bounded worker pool; reuse only snapshots with policy content."""
    pending = [source for source in sources if force or not is_downloaded(source, config)]
    cached = len(sources) - len(pending)
    logger.info("Download batch: %d pending, %d cached", len(pending), cached)
    if not pending:
        return

    worker_count = min(config.max_concurrency, len(pending))
    queue = deque(pending)
    logger.info("Rendering with %d concurrent workers", worker_count)

    async def render() -> None:
        while queue:
            source = queue.popleft()
            try:
                await download_page(context, source, config)
            except Exception:
                logger.exception("Download failed for %s: %s", source.document_id, source.url)
                raise
            if queue:
                await asyncio.sleep(config.request_delay)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=config.headless)
        try:
            context = await browser.new_context()
            try:
                # TaskGroup cancels and joins sibling workers before closing Chromium.
                async with asyncio.TaskGroup() as tasks:
                    for _ in range(worker_count):
                        tasks.create_task(render())
            finally:
                await context.close()
        finally:
            await browser.close()
            logger.debug("Closed Playwright browser")

    logger.info("Acquired %d pages (%d downloaded, %d cached)", len(sources), len(pending), cached)
