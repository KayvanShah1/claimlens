import lancedb
from fastembed import TextEmbedding
from lancedb.rerankers import RRFReranker

from claimlens.reference.models import ChunkRecord, read_manifest
from claimlens.settings import ReferenceSettings


def retrieve(
    config: ReferenceSettings,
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
    table = lancedb.connect(str(config.index_dir)).open_table(config.index.table_name)
    vector = next(iter(model.query_embed(claim)))
    results = (
        table.search(query_type="hybrid", fts_columns="search_text")
        .vector([float(value) for value in vector])
        .text(claim)
        .where(predicate, prefilter=True)
        .distance_type(config.retrieval.distance_type)
        .rerank(RRFReranker())
        .select(list(ChunkRecord.model_fields))
        .limit(limit or config.retrieval.top_k)
        .to_list()
    )
    for row in results:
        row["document_id"] = document_id
        row["source_url"] = document.url
    return results
