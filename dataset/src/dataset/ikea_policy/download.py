"""Download unmodified HTTP response bytes with provenance and resumability."""
import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin
from zipfile import ZipFile, ZIP_DEFLATED

import requests

from .config import REQUEST_DELAY, TIMEOUT, USER_AGENT, normalize_url
from .crawler import load_sources
from .paths import ROOT, RAW, REPORTS, SOURCES, initialize


def fetch(session, url):
    for _ in range(6):
        url = normalize_url(url)
        time.sleep(REQUEST_DELAY)
        response = session.get(url, timeout=TIMEOUT, allow_redirects=False)
        if not response.is_redirect:
            return response
        url = urljoin(url, response.headers["Location"])
    raise ValueError("Too many redirects")


def validate_html(body: bytes):
    title = re.search(rb"<title\b[^>]*>(.*?)</title\s*>", body[:65536], re.I | re.S)
    if not body.strip() or not title:
        raise ValueError("Missing HTML title")
    if re.search(rb"access denied|request blocked|just a moment|captcha", title[1], re.I):
        raise ValueError("Access restriction or challenge page")


def save_one(session, row, force=False):
    doc_id = row["document_id"]
    html, meta = RAW / f"{doc_id}.html", RAW / f"{doc_id}.json"
    if not force and html.exists() and meta.exists():
        previous = json.loads(meta.read_text(encoding="utf-8"))
        if (previous.get("status") == "downloaded" and previous.get("url") == row["url"]
                and previous.get("sha256") == hashlib.sha256(html.read_bytes()).hexdigest()):
            return {**previous, "status": "skipped"}
    record = {**row, "retrieved_at": datetime.now(timezone.utc).isoformat()}
    try:
        response = fetch(session, row["url"])
        record.update(http_status=response.status_code, final_url=response.url,
                      content_type=response.headers.get("Content-Type", ""))
        response.raise_for_status()
        if response.status_code != 200 or "html" not in record["content_type"].lower():
            raise ValueError("Expected HTTP 200 HTML")
        body = response.content
        validate_html(body)
        html.write_bytes(body)
        record.update(status="downloaded", bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        meta.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    except (requests.RequestException, ValueError) as exc:
        record.update(status="failed", error=str(exc))
    return record


def pack(folder, archive):
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zf:
        for path in sorted(folder.iterdir()):
            if path.is_file():
                zf.write(path, path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--id", help="Download one document")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    initialize()
    rows = [r for r in load_sources(SOURCES) if not args.id or r["document_id"] == args.id][:args.limit]
    if not rows:
        parser.error("No matching documents")
    results = []
    with requests.Session() as session:
        session.headers["User-Agent"] = USER_AGENT
        for row in rows:
            record = save_one(session, row, args.force)
            results.append(record)
            print(row["document_id"], record["status"], flush=True)
            if record.get("http_status") in (401, 403, 429) or "Access restriction" in record.get("error", ""):
                break
    (REPORTS / "download.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    pack(RAW, ROOT / "ikea_us_raw.zip")
    return int(len(results) != len(rows) or any(r["status"] == "failed" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
