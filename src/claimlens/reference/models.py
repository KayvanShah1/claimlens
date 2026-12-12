from lancedb.pydantic import LanceModel
from pydantic import BaseModel, TypeAdapter

from claimlens.settings import ReferenceSettings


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


MANIFEST = TypeAdapter(list[ReferenceDocument])


def read_manifest(config: ReferenceSettings) -> list[ReferenceDocument]:
    rows = MANIFEST.validate_json(config.documents_path.read_bytes())
    if not rows:
        raise ValueError("Reference manifest is empty; run ikea-pipeline first")
    return rows
