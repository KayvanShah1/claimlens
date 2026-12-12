import lancedb
from fastembed import TextEmbedding
from lancedb.rerankers import RRFReranker

from cl_utils import get_logger
from claimlens.settings import EMBEDDING_MODEL, IndexSettings

from .chunking import read_manifest
from .models import ChunkRecord, IndexedChunk

logger = get_logger(__name__)
TABLE_NAME = "policy_chunks"


def embedding_model(config: IndexSettings) -> TextEmbedding:
    return TextEmbedding(
        model_name=EMBEDDING_MODEL,
        cache_dir=str(config.models_dir / "fastembed"),
        threads=config.embedding_threads,
    )


def write_index(config: IndexSettings, chunks: list[ChunkRecord], model: TextEmbedding):
    """Embed canonical chunks once and rebuild the local index."""
    if not chunks:
        raise ValueError("No chunks to index")
    vectors = model.passage_embed(
        [chunk.search_text for chunk in chunks],
        batch_size=config.embedding_batch_size,
    )
    rows = [
        IndexedChunk(**chunk.model_dump(), vector=[float(value) for value in vector]).model_dump()
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    db = lancedb.connect(str(config.index_dir))
    table = db.create_table(TABLE_NAME, data=rows, schema=IndexedChunk, mode="overwrite")
    table.create_fts_index("search_text", with_position=True, stem=True, remove_stop_words=False)
    logger.info("Indexed %d chunks in %s", len(rows), config.index_dir)
    return table


def retrieve(
    config: IndexSettings,
    claim: str,
    document_id: str,
    model: TextEmbedding,
    *,
    limit: int | None = None,
) -> list[dict]:
    """Native hybrid retrieval, restricted to the supplied reference document."""
    if not claim.strip():
        raise ValueError("Claim must not be empty")
    document = next((row for row in read_manifest(config) if row.document_id == document_id), None)
    if document is None:
        raise ValueError(f"Unknown reference document: {document_id}")

    # Resolve aliases without duplicating vectors. Include the hash to reject stale content.
    canonical_id = document.canonical_document_id.replace("'", "''")
    digest = document.sha256.replace("'", "''")
    predicate = f"canonical_document_id = '{canonical_id}' AND document_sha256 = '{digest}'"
    table = lancedb.connect(str(config.index_dir)).open_table(TABLE_NAME)
    vector = next(iter(model.query_embed(claim)))
    results = (
        table.search(query_type="hybrid", fts_columns="search_text")
        .vector([float(value) for value in vector])
        .text(claim)
        .where(predicate, prefilter=True)
        .distance_type("cosine")
        .rerank(RRFReranker())
        .select(list(ChunkRecord.model_fields))
        .limit(limit or config.retrieval_top_k)
        .to_list()
    )
    for row in results:
        row["document_id"] = document_id
        row["source_url"] = document.url
    return results
