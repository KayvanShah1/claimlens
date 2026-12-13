import hashlib
import re
from pathlib import Path
from urllib.parse import urljoin
from zipfile import ZipFile

from cl_utils.logger import get_logger
from markdownify import MarkdownConverter
from pydantic import TypeAdapter

from dataset.ikea_policy.acquisition.boilerplate import policy_body
from dataset.ikea_policy.acquisition.crawler import read_sources
from dataset.ikea_policy.acquisition.models import DocumentRecord
from dataset.ikea_policy.config import DatasetConfig, HTMLConfig

logger = get_logger(__name__)


class PolicyMarkdownConverter(MarkdownConverter):
    def convert_a(self, el, text, parent_tags):
        # Linked cards and PDF links can include multiple paragraphs in their label.
        text = re.sub(r"(?<=\S)[ \t]*\n(?:[ \t]*\n)+[ \t]*(?=\S)", " ", text)
        return super().convert_a(el, text, parent_tags)


def convert_html(html: bytes | str, *, base_url: str | None = None, config: HTMLConfig | None = None) -> str:
    body = policy_body(html, config)
    if base_url:
        for link in body.select("a[href]"):
            if link["href"] and not link["href"].startswith("#"):
                link["href"] = urljoin(base_url, link["href"])
    text = PolicyMarkdownConverter(heading_style="ATX", strip=["img"], sup_symbol="<sup>").convert_soup(body)
    if not re.sub(r"^[ \t]*#{1,6}[ \t].*$", "", text, flags=re.MULTILINE).strip():
        raise ValueError("Missing body content after HTML cleanup")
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
    logger.info("Converting HTML from %s", archive or config.raw_dir)
    sources = {row.document_id: row for row in read_sources(config)}
    canonical: dict[str, str] = {}
    documents: list[DocumentRecord] = []

    for doc_id, html in html_entries(archive, config.raw_dir):
        source = sources.get(doc_id)
        try:
            text = convert_html(html, base_url=source.url if source else config.base_url, config=config.html)
        except ValueError as exc:
            raise ValueError(f"Invalid document {doc_id}: {exc}") from exc
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        canonical_id = canonical.setdefault(digest, doc_id)
        output = config.markdown_dir / f"{doc_id}.md"

        if doc_id == canonical_id:
            output.write_text(text, encoding="utf-8")
        else:
            logger.debug("Duplicate %s -> %s", doc_id, canonical_id)
            output.unlink(missing_ok=True)

        documents.append(
            DocumentRecord(
                **(source.model_dump(exclude={"document_id"}, exclude_unset=True) if source else {}),
                document_id=doc_id,
                canonical_document_id=canonical_id,
                sha256=digest,
                file=(config.markdown_dir / f"{canonical_id}.md").relative_to(config.dataset_dir).as_posix()
                if (config.markdown_dir / f"{canonical_id}.md").is_relative_to(config.dataset_dir)
                else str((config.markdown_dir / f"{canonical_id}.md").resolve()),
            )
        )

    if not documents:
        raise ValueError("No HTML documents found")
    config.documents_path.write_bytes(
        TypeAdapter(list[DocumentRecord]).dump_json(documents, indent=2, exclude_unset=True) + b"\n"
    )
    logger.info("Converted %d sources into %d unique Markdown documents", len(documents), len(canonical))
    return documents
