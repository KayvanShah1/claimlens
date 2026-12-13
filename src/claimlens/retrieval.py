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
        .limit(limit or config.retrieval.top_k)
        .to_arrow()
        .select([*ChunkRecord.model_fields, "_relevance_score"])
        .to_pylist()
    )
    for row in results:
        row["document_id"] = document_id
        row["source_url"] = document.url
    return results


if __name__ == "__main__":
    import argparse

    from rich import print_json

    from claimlens.reference.embeddings import embedding_model

    parser = argparse.ArgumentParser(description="Search the local policy index within one reference document.")
    parser.add_argument("document_id", nargs="?", default="IKEA-US-010")
    parser.add_argument("claim", nargs="?", default="Can I return items at a Planning Studio or Pick Up Point?")
    parser.add_argument("--limit", type=int, help="Maximum number of results; defaults to RETRIEVAL__TOP_K")
    args = parser.parse_args()

    config = ReferenceSettings()
    results = retrieve(config, args.claim, args.document_id, embedding_model(config), limit=args.limit)
    print_json(data=results)
