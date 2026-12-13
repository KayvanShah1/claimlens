import os
from collections.abc import Callable

from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from claimlens.reference.models import ChunkRecord, ReferenceDocument
from claimlens.settings import ReferenceSettings


def model_tokenizer(config: ReferenceSettings) -> Callable:
    """Use the BGE tokenizer rather than a different model's token budget."""
    tokenizer_path = hf_hub_download(
        repo_id=config.embedding.tokenizer_repo or config.embedding.model_name,
        filename=config.embedding.tokenizer_filename,
        cache_dir=config.tokenizer_cache_dir,
    )
    tokenizer = Tokenizer.from_file(tokenizer_path)
    tokenizer.no_truncation()
    return lambda text: tokenizer.encode(text, add_special_tokens=False).ids


def chunk_document(
    document: ReferenceDocument,
    markdown: str,
    config: ReferenceSettings,
    tokenize: Callable,
) -> list[ChunkRecord]:
    # Set the default before LlamaIndex loads its NLTK resources.
    os.environ.setdefault("NLTK_DATA", str(config.nltk_dir))
    from llama_index.core import Document
    from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter

    parser = MarkdownNodeParser.from_defaults(header_path_separator=" > ")
    splitter = SentenceSplitter(
        chunk_size=config.chunking.size,
        chunk_overlap=config.chunking.overlap,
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
            if token_count > config.chunking.size:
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
