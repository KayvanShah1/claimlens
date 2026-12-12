from typing import TYPE_CHECKING

from lancedb.pydantic import LanceModel, Vector
from pydantic import BaseModel

from claimlens.settings import EMBEDDING_DIMENSIONS

if TYPE_CHECKING:
    EmbeddingVector = list[float]
else:
    EmbeddingVector = Vector(EMBEDDING_DIMENSIONS)


class ReferenceDocument(BaseModel):
    document_id: str
    canonical_document_id: str
    sha256: str
    file: str
    url: str | None = None


class ChunkRecord(LanceModel):
    chunk_id: str
    canonical_document_id: str
    document_sha256: str
    source_url: str | None
    file: str
    section_index: int
    chunk_index: int
    heading_path: str
    text: str
    search_text: str
    token_count: int


class IndexedChunk(ChunkRecord):
    vector: EmbeddingVector
