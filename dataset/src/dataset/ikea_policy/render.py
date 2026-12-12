"""Optional Playwright rendering for pages whose FAQ content needs JavaScript."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from time import sleep

from .config import REQUEST_DELAY, USER_AGENT, normalize_url
from .crawler import load_sources
from .download import pack, validate_html
from .paths import ROOT, RENDERED, REPORTS, SOURCES, initialize


def render_one(browser, row):
    from playwright.sync_api import Error

    doc_id = row["document_id"]
    record = {**row, "rendered": False, "retrieved_at": datetime.now(timezone.utc).isoformat()}
    page = browser.new_page(viewport={"width": 1280, "height": 800}, user_agent=USER_AGENT)
    try:
        # Prevent top-level navigations out of the authorized scope.
        def guard(route):
            request = route.request
            if request.is_navigation_request() and request.frame == page.main_frame:
                try:
                    normalize_url(request.url)
                except ValueError:
                    route.abort()
                    return
            route.continue_()

        page.route("**/*", guard)
        sleep(REQUEST_DELAY)
        response = page.goto(normalize_url(row["url"]), wait_until="domcontentloaded", timeout=60000)
        record["http_status"] = response.status if response else None
        normalize_url(page.url)
        if response is None or response.status != 200:
            raise ValueError(f"Unexpected navigation status: {record['http_status']}")
        page.locator("main, [role=main]").first.wait_for(timeout=15000)
        # Accordion content is often already present in the DOM. Expand only main-content toggles.
        buttons = page.locator("main button[aria-expanded='false'][aria-controls]")
        warnings = []
        for button in buttons.all():
            try:
                if button.is_visible() and button.get_attribute("aria-expanded") == "false":
                    button.click(timeout=2000)
            except Error as exc:
                warnings.append(str(exc))
        body = page.content().encode("utf-8")
        validate_html(body)
        (RENDERED / f"{doc_id}.html").write_bytes(body)
        record.update(rendered=True, final_url=page.url, sha256=hashlib.sha256(body).hexdigest(),
                      bytes=len(body), accordion_warnings=warnings)
        (RENDERED / f"{doc_id}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    except (Error, ValueError) as exc:
        record["error"] = str(exc)
    finally:
        page.close()
    return record


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--id", help="Render or repair one document")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    initialize()
    rows = [r for r in load_sources(SOURCES) if not args.id or r["document_id"] == args.id][:args.limit]
    if not rows:
        parser.error("No matching documents")
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for row in rows:
                record = render_one(browser, row)
                results.append(record)
                print(row["document_id"], record["rendered"], flush=True)
                if record.get("http_status") in (401, 403, 429) or "Access restriction" in record.get("error", ""):
                    break
        finally:
            browser.close()
    (REPORTS / "render.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    pack(RENDERED, ROOT / "ikea_us_raw_rendered.zip")
    return int(len(results) != len(rows) or any(not r["rendered"] for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
