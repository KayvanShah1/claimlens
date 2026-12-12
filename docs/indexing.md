# Reference indexing and retrieval

The dataset's canonical Markdown files and `documents.json` feed the reference index. No hosted LLM or embedding API is used.

```mermaid
flowchart TD
    A["Canonical Markdown + documents.json"] --> B["LlamaIndex MarkdownNodeParser"]
    B --> C["SentenceSplitter + BGE tokenizer"]
    C --> D["Chunk text + heading ancestry + provenance"]
    D --> E["FastEmbed BGE-small (CPU ONNX)"]
    D --> F[("LanceDB")]
    E --> F
    G["Claim + reference ID"] --> H["Resolve canonical ID and hash"]
    H --> I["Document-scoped exact cosine + BM25"]
    F --> I
    I --> J["Native RRF"]
    J --> K["Candidate evidence"]
    K --> L["Groundedness verification - planned"]
```

## Run

From the project root:

```bash
uv sync --all-packages
uv run --package dataset ikea-pipeline --index-only
```

The normal `ikea-pipeline` command also runs indexing after acquisition and conversion. Index-only mode requires an existing complete dataset manifest. The first run downloads model and tokenizer resources. Re-running replaces the local table; no incremental indexing or ANN index is needed for this corpus.

## Model cache

The shared `CommonSettings.models_dir` defaults to `data/models/`. FastEmbed receives an explicit cache directory, and the Hugging Face tokenizer is downloaded with `hf_hub_download` into a separate cache.

```text
data/models/
  fastembed/      # ONNX embedding model and associated files
  huggingface/    # BGE tokenizer cache
  nltk/           # sentence tokenizer data and stopwords
```

Set `MODELS_DIR` in the root `.env` to move all three default cache paths. Individual overrides are `EMBEDDING_CACHE_DIR`, `TOKENIZER_CACHE_DIR` and `NLTK_DIR`. If the process already defines `NLTK_DATA`, that environment setting takes precedence. Models are downloaded on demand. The default locations are git-ignored.

## Chunking

The Markdown node parser supplies heading ancestry. SentenceSplitter splits within each section using the BGE tokenizer, reserving space for heading context. The stored evidence text is separate from the heading-enriched search text. Canonical documents are indexed once; aliases resolve through the manifest.

The initial defaults are 384 tokens including search context and 32 tokens overlap. Heading-only sections are skipped. SentenceSplitter may divide oversized lists, tables or numbered clauses, and exact line offsets are not recorded. Inspect representative sections before relying on the chunks as evidence.

## Index and retrieval

FastEmbed runs `BAAI/bge-small-en-v1.5` locally via ONNX Runtime. LanceDB stores 384-dimensional Float32 vectors, metadata and a native positional FTS index with stop words retained. Vector search is exhaustive cosine, not HNSW. The hybrid query uses native RRF.

Retrieval requires a reference document ID, resolves its canonical ID, and prefilters both search paths by canonical ID and document hash. Rebuild the index after changing the corpus or chunk settings. An empty candidate set is not an entailment verdict.

```python
from claimlens.reference.embeddings import embedding_model
from claimlens.retrieval import retrieve
from claimlens.settings import ReferenceSettings

config = ReferenceSettings()
model = embedding_model(config)
evidence = retrieve(config, "Items can be returned within 30 days", "IKEA-US-015", model)
```

Reuse one model instance across queries. The example ID must exist in your own manifest.

## Configuration

Optional overrides in the root `.env`:

```dotenv
CHUNKING__SIZE=384
CHUNKING__OVERLAP=32
EMBEDDING__MODEL_NAME=BAAI/bge-small-en-v1.5
EMBEDDING__DIMENSIONS=384
EMBEDDING__MAX_TOKENS=512
EMBEDDING__BATCH_SIZE=64
EMBEDDING__THREADS=8
INDEX__TABLE_NAME=policy_chunks
INDEX__FTS_LANGUAGE=English
INDEX__FTS_WITH_POSITION=true
INDEX__FTS_STEM=true
INDEX__FTS_REMOVE_STOP_WORDS=false
RETRIEVAL__TOP_K=10
RETRIEVAL__DISTANCE_TYPE=cosine
```

The index resides at `data/indexes/ikea_policy/` (git-ignored). The embedding model, dimensions, tokenizer and maximum input length must agree. Choose a FastEmbed-supported model and rebuild the index after changing model, chunking, or FTS settings. The configured dimensions determine the vector schema; the token budget is validated against the configured model limit. Use `EMBEDDING__TOKENIZER_REPO` if the tokenizer lives in a different Hugging Face repository.

## Tests

```bash
uv run --all-packages pytest dataset/tests/test_indexing.py
```

Tests exercise section ancestry, canonical deduplication, configurable vector dimensions, environment overrides and reference-scoped hybrid retrieval using synthetic documents and fake embeddings. Real model inference and Windows dependency resolution require a local smoke test.
