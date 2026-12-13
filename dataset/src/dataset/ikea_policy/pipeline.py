import argparse
import asyncio
from pathlib import Path

from cl_utils import OperationLogContext, get_logger
from dataset.ikea_policy.acquisition.converter import convert_documents
from dataset.ikea_policy.acquisition.crawler import crawl
from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.indexing.index import build_index

logger = get_logger(__name__)


async def run_pipeline(
    config: DatasetConfig,
    *,
    archive: Path | None = None,
    refresh_map: bool = False,
    index_only: bool = False,
):
    """Prepare the reference corpus and build its local search index."""
    if sum((archive is not None, refresh_map, index_only)) > 1:
        raise ValueError("archive, refresh_map and index_only are mutually exclusive")

    operation = OperationLogContext("ikea_policy_pipeline")
    logger.info("Starting dataset pipeline", extra=operation.started_extra())
    try:
        if not index_only:
            if archive is None:
                await crawl(config, refresh_map=refresh_map)
            documents = convert_documents(config, archive)
            logger.info(
                "Prepared %d sources (%d unique documents)",
                len(documents),
                len({doc.canonical_document_id for doc in documents}),
            )
        table = build_index(config)
        chunk_count = table.count_rows()
        if chunk_count == 0:
            raise ValueError("Reference index is empty")
    except Exception:
        logger.exception("Dataset pipeline failed", extra=operation.completed_extra())
        raise

    logger.info("Dataset pipeline completed", extra=operation.completed_extra(chunk_count=chunk_count))
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description="Acquire, convert and index the IKEA policy dataset.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--archive", type=Path, help="Convert a local HTML archive and build the index")
    mode.add_argument("--refresh-map", action="store_true", help="Refresh Firecrawl discovery before crawling")
    mode.add_argument("--index-only", action="store_true", help="Rebuild the index from existing Markdown")
    args = parser.parse_args()

    asyncio.run(
        run_pipeline(
            DatasetConfig(),
            archive=args.archive,
            refresh_map=args.refresh_map,
            index_only=args.index_only,
        )
    )


if __name__ == "__main__":
    main()
