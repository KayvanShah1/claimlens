import lancedb
from fastembed import TextEmbedding
from lancedb.index import FTS

from cl_utils import OperationLogContext, get_logger
from claimlens.reference.chunking import model_tokenizer
from claimlens.reference.embeddings import embedding_model
from claimlens.reference.models import ChunkRecord
from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.indexing.chunking import load_chunks
from dataset.ikea_policy.indexing.embeddings import embed_chunks
from dataset.ikea_policy.indexing.models import indexed_chunk_schema

logger = get_logger(__name__)


def write_index(config: DatasetConfig, chunks: list[ChunkRecord], model: TextEmbedding):
    if not chunks:
        raise ValueError("No chunks to index")
    rows = embed_chunks(config, chunks, model)
    db = lancedb.connect(str(config.index_dir))
    table = db.create_table(
        config.index.table_name, data=rows, schema=indexed_chunk_schema(config.embedding.dimensions), mode="overwrite"
    )
    table.create_index(
        "search_text",
        config=FTS(
            language=config.index.fts_language,
            with_position=config.index.fts_with_position,
            stem=config.index.fts_stem,
            remove_stop_words=config.index.fts_remove_stop_words,
        ),
    )
    logger.info("Indexed %d chunks in %s", len(rows), config.index_dir)
    return table


def build_index(config: DatasetConfig):
    operation = OperationLogContext("reference_indexing")
    logger.info("Building reference index", extra=operation.started_extra())
    try:
        chunks = load_chunks(config, model_tokenizer(config))
        table = write_index(config, chunks, embedding_model(config))
    except Exception:
        logger.exception("Reference indexing failed", extra=operation.completed_extra())
        raise
    logger.info("Reference index built", extra=operation.completed_extra(chunk_count=len(chunks)))
    return table
