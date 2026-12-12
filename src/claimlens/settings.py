from pathlib import Path

from cl_utils.settings import PROJECT_ROOT, BaseProjectSettings
from pydantic import Field, model_validator

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSIONS = 384


class IndexSettings(BaseProjectSettings):
    project_root: Path = PROJECT_ROOT
    dataset_dir: Path = Field(default_factory=lambda data: data["project_root"] / "data" / "ikea_policy")
    documents_path: Path = Field(default_factory=lambda data: data["dataset_dir"] / "documents.json")
    index_dir: Path = Field(default_factory=lambda data: data["project_root"] / "data" / "indexes" / "ikea_policy")

    chunk_size: int = Field(default=384, ge=64, le=480)
    chunk_overlap: int = Field(default=32, ge=0)
    embedding_batch_size: int = Field(default=64, ge=1)
    embedding_threads: int = Field(default=8, ge=1)
    retrieval_top_k: int = Field(default=10, ge=1)

    @model_validator(mode="after")
    def validate_chunk_overlap(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self

    def model_post_init(self, __context, /) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    from rich.pretty import pretty_repr

    from cl_utils import get_logger

    logger = get_logger("claimlens.settings")
    logger.info(pretty_repr(IndexSettings().model_dump()))
