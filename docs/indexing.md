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

From the project root in PowerShell:

```powershell
uv sync --all-packages
$env:NLTK_DATA = Join-Path $PWD 'data/models/nltk'
uv run claimlens-index
```

In Bash, use `export NLTK_DATA="$PWD/data/models/nltk"`. A VS Code workspace can set `NLTK_DATA` to `${workspaceFolder}/data/models/nltk` under `terminal.integrated.env.windows`. Open a new terminal after changing the setting. LlamaIndex downloads its NLTK data there as needed, outside the virtual environment.

The pipeline requires a complete dataset manifest. The first run downloads the pretrained model and tokenizer. Re-running replaces the local table; no incremental indexing or ANN index is needed for this corpus.

## Model cache

The shared `CommonSettings.models_dir` defaults to `data/models/`. FastEmbed receives an explicit cache directory, and the Hugging Face tokenizer is downloaded with `hf_hub_download` into a separate cache.

```text
data/models/
  fastembed/      # ONNX embedding model and associated files
  huggingface/    # BGE tokenizer cache
  nltk/           # sentence tokenizer data and stopwords
```

Set `MODELS_DIR` in the root `.env` to move the FastEmbed and Hugging Face caches, and `NLTK_DATA` to move the NLTK cache. Models are downloaded on demand. The default locations are git-ignored.

## Chunking

The Markdown node parser supplies heading ancestry. SentenceSplitter splits within each section using the BGE tokenizer, reserving space for heading context. The stored evidence text is separate from the heading-enriched search text. Canonical documents are indexed once; aliases resolve through the manifest.

The initial defaults are 384 tokens including search context and 32 tokens overlap. Heading-only sections are skipped. SentenceSplitter may divide oversized lists, tables or numbered clauses, and exact line offsets are not recorded. Inspect representative sections before relying on the chunks as evidence.

## Index and retrieval

FastEmbed runs `BAAI/bge-small-en-v1.5` locally via ONNX Runtime. LanceDB stores 384-dimensional Float32 vectors, metadata and a native positional FTS index with stop words retained. Vector search is exhaustive cosine, not HNSW. The hybrid query uses native RRF.

Retrieval requires a reference document ID, resolves its canonical ID, and prefilters both search paths by canonical ID and document hash. Rebuild the index after changing the corpus or chunk settings. An empty candidate set is not an entailment verdict.

```python
from claimlens.indexing.index import embedding_model, retrieve
from claimlens.settings import IndexSettings

config = IndexSettings()
model = embedding_model(config)
evidence = retrieve(config, "Items can be returned within 30 days", "IKEA-US-015", model)
```

Reuse one model instance across queries. The example ID must exist in your own manifest.

## Configuration

Optional overrides in the root `.env`:

```dotenv
CHUNK_SIZE=384
CHUNK_OVERLAP=32
EMBEDDING_BATCH_SIZE=64
EMBEDDING_THREADS=8
RETRIEVAL_TOP_K=10
```

The index resides at `data/indexes/ikea_policy/` (git-ignored). Model and vector dimensions are fixed for this first implementation to keep the schema and tokenizer consistent.

## Tests

```bash
uv run pytest tests/test_indexing.py
```

Tests exercise section ancestry, canonical deduplication and reference-scoped hybrid retrieval using synthetic documents and fake embeddings. Real model inference and Windows dependency resolution require a local smoke test.
