"""Convert HTML into Markdown and deduplicate identical cleaned documents."""
import argparse
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile

from markdownify import markdownify
from pydantic import TypeAdapter

from .boilerplate import policy_body
from .config import DatasetConfig
from .crawler import read_sources
from .models import DocumentRecord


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


def convert_documents(config: DatasetConfig, archive: Path | None = None) -> list[DocumentRecord]:
    """Keep one Markdown file per exact content hash, with all source aliases."""
    sources = {row.document_id: row for row in read_sources(config)}
    canonical: dict[str, str] = {}
    documents: list[DocumentRecord] = []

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

        source = sources.get(doc_id)
        documents.append(
            DocumentRecord(
                **(source.model_dump(exclude={"document_id"}, exclude_unset=True) if source else {}),
                document_id=doc_id,
                canonical_document_id=canonical_id,
                sha256=digest,
                file=f"markdown/{canonical_id}.md",
            )
        )

    if not documents:
        raise ValueError("No HTML documents found")
    config.documents_path.write_bytes(
        TypeAdapter(list[DocumentRecord]).dump_json(documents, indent=2, exclude_unset=True) + b"\n"
    )
    print(f"{len(documents)} sources, {len(canonical)} unique Markdown documents")
    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Existing rendered HTML ZIP")
    args = parser.parse_args()
    convert_documents(DatasetConfig(), args.archive)


if __name__ == "__main__":
    main()
