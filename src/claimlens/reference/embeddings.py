from fastembed import TextEmbedding

from claimlens.settings import ReferenceSettings


def embedding_model(config: ReferenceSettings) -> TextEmbedding:
    return TextEmbedding(
        model_name=config.embedding.model_name,
        cache_dir=str(config.embedding_cache_dir),
        threads=config.embedding.threads,
    )
