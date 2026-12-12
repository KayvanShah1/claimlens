"""Faithful HTML-to-Markdown conversion; accepts existing ZIPs without redownloading."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from markdownify import markdownify

from .boilerplate import policy_body
from .crawler import load_sources
from .download import pack
from .paths import ROOT, MARKDOWN, RAW, RENDERED, REPORTS, SOURCES, initialize


def convert_html(html: bytes | str) -> str:
    body = policy_body(html)
    # Keep indentation, paragraphs, nested lists, tables and the original wording.
    text = markdownify(str(body), heading_style="ATX", strip=["img", "button"])
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise ValueError("Empty Markdown")
    return text + "\n"


def html_entries(archive: Path | None):
    if archive:
        with ZipFile(archive) as zf:
            for name in zf.namelist():
                if name.endswith(".html"):
                    yield Path(name).stem, zf.read(name)
    else:
        paths = {p.stem: p for p in RAW.glob("*.html")}
        paths.update({p.stem: p for p in RENDERED.glob("*.html")})
        for doc_id, path in sorted(paths.items()):
            yield doc_id, path.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Existing raw or rendered HTML ZIP")
    parser.add_argument("--id", help="Convert one document")
    args = parser.parse_args()
    initialize()
    known = {row["document_id"] for row in load_sources(SOURCES)}
    results, seen = [], set()
    for doc_id, html in html_entries(args.archive):
        if args.id and doc_id != args.id:
            continue
        if doc_id not in known or doc_id in seen:
            results.append({"document_id": doc_id, "error": "Unknown or duplicate document ID"})
            continue
        seen.add(doc_id)
        try:
            text = convert_html(html)
            (MARKDOWN / f"{doc_id}.md").write_text(text, encoding="utf-8")
            results.append({"document_id": doc_id, "chars": len(text),
                            "html_sha256": hashlib.sha256(html).hexdigest()})
        except ValueError as exc:
            results.append({"document_id": doc_id, "error": str(exc)})
    expected = {args.id} if args.id else known
    missing = sorted(expected - seen)
    (REPORTS / "conversion.json").write_text(json.dumps({"results": results, "missing": missing}, indent=2), encoding="utf-8")
    pack(MARKDOWN, ROOT / "ikea_us_markdown.zip")
    print(f"Converted {sum('chars' in r for r in results)} documents; missing {len(missing)}")
    return int(bool(missing) or not results or any("error" in r for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
