from lancedb.pydantic import Vector
from pydantic import create_model

from claimlens.reference.models import ChunkRecord


def indexed_chunk_schema(dimensions: int):
    """Match the LanceDB vector schema to the configured embedding dimension."""
    return create_model("IndexedChunk", __base__=ChunkRecord, vector=(Vector(dimensions), ...))
