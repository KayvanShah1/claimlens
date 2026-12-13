import hashlib
from collections.abc import Callable

from cl_utils import get_logger
from claimlens.reference.chunking import chunk_document
from claimlens.reference.models import ChunkRecord, read_manifest
from dataset.ikea_policy.config import DatasetConfig

logger = get_logger(__name__)


def load_chunks(config: DatasetConfig, tokenize: Callable) -> list[ChunkRecord]:
    rows = read_manifest(config)
    canonical = {row.document_id: row for row in rows if row.document_id == row.canonical_document_id}
    for row in rows:
        source = canonical.get(row.canonical_document_id)
        if source is None or (row.sha256, row.file) != (source.sha256, source.file):
            raise ValueError(f"Invalid canonical reference: {row.document_id}")

    chunks = []
    for document in canonical.values():
        path = config.dataset_dir / document.file
        markdown = path.read_text(encoding="utf-8")
        if hashlib.sha256(markdown.encode("utf-8")).hexdigest() != document.sha256:
            raise ValueError(f"Markdown hash mismatch: {document.document_id}; regenerate documents.json")
        document_chunks = chunk_document(document, markdown, config, tokenize)
        if not document_chunks:
            raise ValueError(f"No evidence chunks: {document.document_id}")
        chunks.extend(document_chunks)

    logger.info("Parsed %d canonical documents into %d chunks (%d source IDs)", len(canonical), len(chunks), len(rows))
    return chunks
