"""Run the IKEA policy dataset preparation pipeline."""

import argparse
import asyncio
from pathlib import Path

from cl_utils.settings import settings
from rich import get_console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from cl_utils import OperationLogContext, get_logger

from .config import DatasetConfig
from .converter import convert_documents
from .crawler import crawl
from .models import DocumentRecord

logger = get_logger(__name__)


async def run_pipeline(
    config: DatasetConfig,
    *,
    archive: Path | None = None,
    refresh_map: bool = False,
) -> list[DocumentRecord]:
    """Acquire and convert policies, or convert an existing HTML archive offline."""
    operation = OperationLogContext("ikea_policy_pipeline")
    logger.info("Starting dataset pipeline", extra=operation.started_extra())

    console = get_console()
    with_progress = settings.logging.console_enabled and console.is_terminal

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
            disable=not with_progress,
            transient=True,
        ) as progress:
            if archive is None:
                await crawl(config, refresh_map=refresh_map, progress=progress)

            documents = convert_documents(config, archive)
    except Exception:
        logger.exception("Dataset pipeline failed", extra=operation.completed_extra())
        raise

    logger.info(
        "Dataset pipeline completed",
        extra=operation.completed_extra(
            source_count=len(documents),
            unique_documents=len({doc.canonical_document_id for doc in documents}),
        ),
    )
    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--archive", type=Path, help="Convert an existing HTML archive without network requests")
    mode.add_argument("--refresh-map", action="store_true", help="Refresh Firecrawl discovery before crawling")
    args = parser.parse_args()

    asyncio.run(run_pipeline(DatasetConfig(), archive=args.archive, refresh_map=args.refresh_map))


if __name__ == "__main__":
    main()
