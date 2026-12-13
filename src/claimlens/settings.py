from pathlib import Path
from typing import Literal

from cl_utils.settings import CommonSettings
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator


class ChunkingConfig(BaseModel):
    size: int = Field(default=384, ge=64)
    overlap: int = Field(default=32, ge=0)

    @model_validator(mode="after")
    def validate_overlap(self):
        if self.overlap >= self.size:
            raise ValueError("chunk overlap must be smaller than chunk size")
        return self


class EmbeddingConfig(BaseModel):
    model_name: str = "BAAI/bge-small-en-v1.5"
    dimensions: int = Field(default=384, ge=1)
    max_tokens: int = Field(default=512, ge=64)
    batch_size: int = Field(default=64, ge=1)
    threads: int = Field(default=8, ge=1)
    tokenizer_repo: str | None = None
    tokenizer_filename: str = "tokenizer.json"


class IndexConfig(BaseModel):
    table_name: str = "policy_chunks"
    fts_language: str = "English"
    fts_with_position: bool = True
    fts_stem: bool = True
    fts_remove_stop_words: bool = False


class RetrievalConfig(BaseModel):
    top_k: int = Field(default=10, ge=1)
    distance_type: Literal["cosine", "l2", "dot"] = "cosine"


class ReferenceSettings(CommonSettings):
    dataset_dir: Path = Field(default_factory=lambda data: data["data_dir"] / "ikea_policy")
    documents_path: Path = Field(default_factory=lambda data: data["dataset_dir"] / "documents.json")
    index_dir: Path = Field(default_factory=lambda data: data["data_dir"] / "indexes" / "ikea_policy")
    embedding_cache_dir: Path = Field(default_factory=lambda data: data["models_dir"] / "fastembed")
    tokenizer_cache_dir: Path = Field(default_factory=lambda data: data["models_dir"] / "huggingface")
    nltk_dir: Path = Field(default_factory=lambda data: data["models_dir"] / "nltk")

    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    index: IndexConfig = Field(default_factory=IndexConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)

    @model_validator(mode="after")
    def validate_token_budget(self):
        if self.chunking.size + 2 > self.embedding.max_tokens:
            raise ValueError("chunk size must leave space for embedding model special tokens")
        return self

    def model_post_init(self, __context, /) -> None:
        super().model_post_init(__context)
        for path in (self.index_dir, self.embedding_cache_dir, self.tokenizer_cache_dir, self.nltk_dir):
            path.mkdir(parents=True, exist_ok=True)


class GroqConfig(BaseModel):
    api_keys: list[SecretStr] = Field(default_factory=list)
    base_url: str = "https://api.groq.com/openai/v1"
    primary_model: str = "openai/gpt-oss-120b"
    fallback_models: list[str] = Field(
        default_factory=lambda: ["openai/gpt-oss-20b", "qwen/qwen3.6-27b", "qwen/qwen3.8-27b"],
    )
    strict_schema_models: list[str] = Field(
        default_factory=lambda: ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
    )
    timeout_seconds: float = Field(default=30, gt=0)
    temperature: float = Field(default=0, ge=0, le=2)

    @field_validator("api_keys")
    @classmethod
    def validate_api_keys(cls, keys: list[SecretStr]) -> list[SecretStr]:
        unique = {}
        for key in keys:
            value = key.get_secret_value().strip()
            if not value or value == "<API_KEY>":
                raise ValueError("GROQ__API_KEYS contains an unconfigured key")
            unique.setdefault(value, SecretStr(value))
        return list(unique.values())


class NLIConfig(BaseModel):
    model_name: str = "cross-encoder/nli-MiniLM2-L6-H768"
    model_filename: str = "onnx/model_quint8_avx2.onnx"
    tokenizer_filename: str = "tokenizer.json"
    config_filename: str = "config.json"
    max_tokens: int = Field(default=512, ge=64, le=512)
    window_size: int = Field(default=384, ge=16)
    window_overlap: int = Field(default=32, ge=0)
    batch_size: int = Field(default=16, ge=1)
    threads: int = Field(default=8, ge=1)
    entailment_threshold: float = Field(default=0.75, gt=0.5, le=1)
    contradiction_threshold: float = Field(default=0.75, gt=0.5, le=1)

    @model_validator(mode="after")
    def validate_window(self):
        if self.window_overlap >= self.window_size:
            raise ValueError("NLI overlap must be smaller than window size")
        return self


class CheckerSettings(ReferenceSettings):
    groq: GroqConfig = Field(default_factory=GroqConfig)
    nli: NLIConfig = Field(default_factory=NLIConfig)
    extraction_mode: Literal["auto", "groq", "sentence"] = "auto"
    nli_cache_dir: Path = Field(default_factory=lambda data: data["models_dir"] / "nli")

    def model_post_init(self, __context, /) -> None:
        super().model_post_init(__context)
        self.nli_cache_dir.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    from rich.pretty import pretty_repr

    from cl_utils import get_logger

    logger = get_logger("claimlens.settings")
    logger.info(pretty_repr(CheckerSettings().model_dump(exclude={"groq": {"api_keys"}})))
