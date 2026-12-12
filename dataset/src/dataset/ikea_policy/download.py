"""Download rendered HTML and source metadata with Playwright."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from time import sleep

from playwright.sync_api import Page, sync_playwright

from .config import DatasetConfig
from .crawler import normalize_url
from .paths import RAW_DIR, SOURCES, initialize


def download_page(page: Page, source: dict, config: DatasetConfig) -> None:
    url = normalize_url(source["url"], config.base_url)
    if url is None:
        raise ValueError(f"Out-of-scope URL: {source['url']}")
    response = page.goto(url, wait_until="domcontentloaded", timeout=config.timeout_ms)
    if response is None or not response.ok:
        raise RuntimeError(f"Download failed: {url} ({response.status if response else 'no response'})")
    if normalize_url(page.url, config.base_url) is None:
        raise RuntimeError(f"Unexpected redirect: {page.url}")

    main = page.locator("main, [role=main]").first
    main.wait_for(timeout=config.timeout_ms)
    # Expand visible FAQ controls, not unrelated navigation buttons.
    for button in main.locator("button[aria-expanded='false'][aria-controls]").all():
        if button.is_visible() and button.get_attribute("aria-expanded") == "false":
            button.click(timeout=5_000)

    data = page.content().encode("utf-8")
    doc_id = source["document_id"]
    (RAW_DIR / f"{doc_id}.html").write_bytes(data)
    record = {
        **source, "final_url": page.url, "http_status": response.status,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "rendered": True, "sha256": hashlib.sha256(data).hexdigest(),
    }
    (RAW_DIR / f"{doc_id}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="Download one document")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    config = DatasetConfig()
    initialize()
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    sources = [s for s in sources if not args.id or s["document_id"] == args.id][:args.limit]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        for source in sources:
            doc_id = source["document_id"]
            if not args.force and (RAW_DIR / f"{doc_id}.html").exists() and (RAW_DIR / f"{doc_id}.json").exists():
                continue
            sleep(config.request_delay)
            download_page(page, source, config)
            print(f"Downloaded {doc_id}")
        browser.close()


if __name__ == "__main__":
    main()
