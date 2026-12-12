"""Convert HTML into Markdown and deduplicate identical cleaned documents."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from markdownify import markdownify

from .boilerplate import policy_body
from .config import DatasetConfig
from .crawler import read_sources


def convert_html(html: bytes | str) -> str:
    text = markdownify(str(policy_body(html)), heading_style="ATX", strip=["img"])
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def html_entries(archive: Path | None, raw_dir: Path):
    if archive:
        with ZipFile(archive) as zf:
            for name in sorted(zf.namelist()):
                if name.endswith(".html"):
                    yield Path(name).stem, zf.read(name)
    else:
        for path in sorted(raw_dir.glob("*.html")):
            yield path.stem, path.read_bytes()


def convert_documents(config: DatasetConfig, archive: Path | None = None) -> list[dict]:
    """Keep one Markdown file per exact content hash, with all source aliases."""
    sources = {row["document_id"]: row for row in read_sources(config)}
    canonical = {}
    documents = []

    for doc_id, html in html_entries(archive, config.raw_dir):
        text = convert_html(html)
        if not text.strip():
            raise ValueError(f"Empty document: {doc_id}")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        canonical_id = canonical.setdefault(digest, doc_id)
        output = config.markdown_dir / f"{doc_id}.md"

        if doc_id == canonical_id:
            output.write_text(text, encoding="utf-8")
        else:
            output.unlink(missing_ok=True)

        documents.append({
            **sources.get(doc_id, {}),
            "document_id": doc_id,
            "canonical_document_id": canonical_id,
            "sha256": digest,
            "file": f"markdown/{canonical_id}.md",
        })

    if not documents:
        raise ValueError("No HTML documents found")
    config.documents_path.write_text(json.dumps(documents, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(documents)} sources, {len(canonical)} unique Markdown documents")
    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Existing rendered HTML ZIP")
    args = parser.parse_args()
    convert_documents(DatasetConfig(), args.archive)


if __name__ == "__main__":
    main()
