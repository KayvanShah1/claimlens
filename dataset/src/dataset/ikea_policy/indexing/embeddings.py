from fastembed import TextEmbedding

from claimlens.reference.models import ChunkRecord
from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.indexing.models import indexed_chunk_schema


def embed_chunks(config: DatasetConfig, chunks: list[ChunkRecord], model: TextEmbedding) -> list[dict]:
    schema = indexed_chunk_schema(config.embedding.dimensions)
    vectors = model.passage_embed(
        [chunk.search_text for chunk in chunks],
        batch_size=config.embedding.batch_size,
    )
    return [
        schema(**chunk.model_dump(), vector=[float(value) for value in vector]).model_dump()
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
