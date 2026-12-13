"""Interchangeable evidence sources for raw text and pre-indexed documents."""

from collections.abc import Callable

from claimlens.settings import ReferenceSettings
from claimlens.verification.models import Evidence

EvidenceSource = Callable[[str], list[Evidence]]


def raw_reference(reference: str) -> EvidenceSource:
    if not reference.strip():
        raise ValueError("Reference must not be empty")
    return lambda _: [Evidence(chunk_id="reference", text=reference)]


class IndexedReference:
    """Document-scoped hybrid search, with a lazily reused embedding model."""

    def __init__(self, config: ReferenceSettings):
        self.config = config
        self.embedding = None

    def search(self, document_id: str, claim: str) -> list[Evidence]:
        from claimlens.reference.embeddings import embedding_model
        from claimlens.retrieval import retrieve

        if self.embedding is None:
            self.embedding = embedding_model(self.config)
        rows = retrieve(self.config, claim, document_id, self.embedding)
        return [
            Evidence(chunk_id=row["chunk_id"], text=row["search_text"], source_url=row["source_url"])
            for row in rows
        ]

    def for_document(self, document_id: str) -> EvidenceSource:
        return lambda claim: self.search(document_id, claim)
