import hashlib
import json

from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.indexing.chunking import load_chunks
from dataset.ikea_policy.indexing.index import write_index

from claimlens.retrieval import retrieve
from claimlens.settings import ReferenceSettings


def fixture_corpus(tmp_path):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, firecrawl_api_key="test-key")
    markdown_dir = config.dataset_dir / "markdown"
    markdown_dir.mkdir(parents=True, exist_ok=True)
    docs = {
        "001": "# Returns\n\n## Eligibility\n\nItems may be returned within 30 days.\n\n"
        "## Exceptions\n\nCustomized products cannot be returned.\n",
        "002": "# Delivery\n\nDelivery takes 10 days.\n",
    }
    records = []
    for doc_id, text in docs.items():
        file = f"markdown/{doc_id}.md"
        (config.dataset_dir / file).write_text(text, encoding="utf-8")
        records.append(
            {
                "document_id": doc_id,
                "canonical_document_id": doc_id,
                "file": file,
                "url": f"https://example.com/{doc_id}",
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
        )
    records.append({**records[0], "document_id": "003", "url": "https://example.com/003"})
    config.documents_path.write_text(json.dumps(records), encoding="utf-8")
    return config


def test_section_chunks_and_alias_deduplication(tmp_path):
    config = fixture_corpus(tmp_path)
    chunks = load_chunks(config, str.split)
    assert {chunk.canonical_document_id for chunk in chunks} == {"001", "002"}
    assert len({chunk.chunk_id for chunk in chunks}) == len(chunks)
    exception = next(chunk for chunk in chunks if "Customized products" in chunk.text)
    assert "Returns > Exceptions" in exception.heading_path
    assert all("Delivery takes" not in chunk.text for chunk in chunks if chunk.canonical_document_id == "001")
    assert all(chunk.token_count <= config.chunking.size for chunk in chunks)


def test_hybrid_retrieval_stays_in_reference(tmp_path):
    class FakeEmbedder:
        def passage_embed(self, texts, **kwargs):
            for _ in texts:
                yield [1.0] + [0.0] * (config.embedding.dimensions - 1)

        def query_embed(self, query):
            yield [1.0] + [0.0] * (config.embedding.dimensions - 1)

    config = fixture_corpus(tmp_path)
    model = FakeEmbedder()
    chunks = load_chunks(config, str.split)
    write_index(config, chunks, model)
    results = retrieve(config, "Delivery takes 10 days", "003", model)
    assert results
    assert all(row["canonical_document_id"] == "001" for row in results)
    assert all(row["document_id"] == "003" and row["source_url"] == "https://example.com/003" for row in results)


def test_model_paths_use_shared_settings(tmp_path):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, firecrawl_api_key="test-key")
    assert config.models_dir == tmp_path / "data" / "models"
    assert config.models_dir.is_dir()

    assert config.embedding_cache_dir == config.models_dir / "fastembed"
    assert config.tokenizer_cache_dir == config.models_dir / "huggingface"
    assert config.nltk_dir == config.models_dir / "nltk"

    custom = tmp_path / "model_cache"
    config = DatasetConfig(project_root=tmp_path, models_dir=custom, _env_file=None, firecrawl_api_key="test-key")
    assert config.models_dir == custom
    assert custom.is_dir()


def test_nested_environment_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CHUNKING__SIZE", "128")
    monkeypatch.setenv("CHUNKING__OVERLAP", "16")
    monkeypatch.setenv("EMBEDDING__MODEL_NAME", "example/model")
    monkeypatch.setenv("EMBEDDING__DIMENSIONS", "8")
    monkeypatch.setenv("EMBEDDING__BATCH_SIZE", "4")
    monkeypatch.setenv("INDEX__TABLE_NAME", "custom_chunks")
    monkeypatch.setenv("RETRIEVAL__TOP_K", "3")
    config = DatasetConfig(project_root=tmp_path, _env_file=None, firecrawl_api_key="test-key")
    runtime = ReferenceSettings(project_root=tmp_path, _env_file=None)
    assert config.chunking.size == 128
    assert config.chunking.overlap == 16
    assert config.embedding.model_name == "example/model"
    assert config.embedding.dimensions == 8
    assert config.embedding.batch_size == 4
    assert config.index.table_name == "custom_chunks"
    assert config.retrieval.top_k == 3
    assert config.embedding == runtime.embedding
    assert config.index_dir == runtime.index_dir


def test_custom_dimension_and_table(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBEDDING__DIMENSIONS", "8")
    monkeypatch.setenv("INDEX__TABLE_NAME", "custom_chunks")
    config = fixture_corpus(tmp_path)

    class FakeEmbedder:
        def passage_embed(self, texts, **kwargs):
            for _ in texts:
                yield [1.0] + [0.0] * 7

    chunks = load_chunks(config, str.split)
    table = write_index(config, chunks, FakeEmbedder())
    assert table.count_rows() == len(chunks)
    assert table.schema.field("vector").type.list_size == 8
