import hashlib
from collections.abc import Callable

from cl_utils import get_logger
from huggingface_hub import hf_hub_download
from llama_index.core import Document
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from pydantic import TypeAdapter
from tokenizers import Tokenizer

from claimlens.settings import EMBEDDING_MODEL, IndexSettings

from .models import ChunkRecord, ReferenceDocument

logger = get_logger(__name__)
MANIFEST = TypeAdapter(list[ReferenceDocument])


def read_manifest(config: IndexSettings) -> list[ReferenceDocument]:
    rows = MANIFEST.validate_json(config.documents_path.read_bytes())
    if not rows:
        raise ValueError("Reference manifest is empty; run ikea-pipeline first")
    return rows


def model_tokenizer(config: IndexSettings) -> Callable:
    """Use the BGE tokenizer rather than a different model's token budget."""
    tokenizer_path = hf_hub_download(
        repo_id=EMBEDDING_MODEL,
        filename="tokenizer.json",
        cache_dir=config.models_dir / "huggingface",
    )
    tokenizer = Tokenizer.from_file(tokenizer_path)
    tokenizer.no_truncation()
    return lambda text: tokenizer.encode(text, add_special_tokens=False).ids


def chunk_document(
    document: ReferenceDocument,
    markdown: str,
    config: IndexSettings,
    tokenize: Callable,
) -> list[ChunkRecord]:
    parser = MarkdownNodeParser.from_defaults(header_path_separator=" > ")
    splitter = SentenceSplitter(
        chunk_size=config.chunk_size,
        chunk_overlap=config.chunk_overlap,
        tokenizer=tokenize,
    )
    sections = parser.get_nodes_from_documents([Document(text=markdown, id_=document.canonical_document_id)])
    chunks = []

    for section_index, section in enumerate(sections):
        text = section.text.strip()
        first, _, remainder = text.partition("\n")
        ancestry = section.metadata.get("header_path", "").removeprefix(" > ").removesuffix(" > ")
        heading = first.lstrip("#").strip() if first.startswith("#") else ""
        if heading and not remainder.strip():
            continue
        heading_path = " > ".join(part for part in (ancestry, heading) if part)

        # Reserve room for heading ancestry in the actual embedding input.
        for chunk_index, chunk in enumerate(splitter.split_text_metadata_aware(text, heading_path)):
            search_text = f"{heading_path}\n\n{chunk}" if heading_path else chunk
            token_count = len(tokenize(search_text))
            if token_count > config.chunk_size:
                raise ValueError(f"Chunk exceeds token budget: {document.document_id}, section {section_index}")
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{document.canonical_document_id}:{section_index}:{chunk_index}",
                    canonical_document_id=document.canonical_document_id,
                    document_sha256=document.sha256,
                    source_url=document.url,
                    file=document.file,
                    section_index=section_index,
                    chunk_index=chunk_index,
                    heading_path=heading_path,
                    text=chunk,
                    search_text=search_text,
                    token_count=token_count,
                )
            )
    return chunks


def load_chunks(config: IndexSettings, tokenize: Callable) -> list[ChunkRecord]:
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
