from cl_utils import OperationLogContext, get_logger

from claimlens.settings import IndexSettings

from .chunking import load_chunks, model_tokenizer
from .index import embedding_model, write_index

logger = get_logger(__name__)


def build_index(config: IndexSettings):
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


def main() -> None:
    build_index(IndexSettings())


if __name__ == "__main__":
    main()
