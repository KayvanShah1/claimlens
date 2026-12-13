# Reference indexing and retrieval

The reference index helps the checker locate relevant policy evidence without sending the entire corpus to a hosted model. Semantic similarity is used to retrieve candidates, not to decide whether a claim is true.

## Index construction

```mermaid
flowchart LR
    A[Canonical Markdown] --> B[Parse sections]
    B --> C[Token-aware chunks]
    C --> D[Local embeddings]
    C --> E[(LanceDB)]
    D --> E
```

LlamaIndex's Markdown parser retains heading ancestry. Its sentence splitter uses the embedding model's tokenizer and reserves space for heading context. Defaults are 384 tokens per chunk and 32 tokens of overlap. Heading-only sections are skipped.

Each chunk retains the reference ID, content hash, source URL, heading hierarchy and sequence position. The original evidence text is stored separately from heading-enriched search text. The manifest resolves aliases so identical documents are embedded only once; hashes are validated before indexing.

FastEmbed runs BGE-small-en-v1.5 through ONNX Runtime on CPU. The default model produces 384-dimensional embeddings. LanceDB stores vectors, evidence and metadata, with a positional full-text index over the search text.

## Evidence retrieval

```mermaid
flowchart TD
    A[Claim and reference ID] --> B[Restrict to reference]
    B --> C[Semantic search]
    B --> D[Keyword search]
    C --> E[Reciprocal rank fusion]
    D --> E
    E --> F[Ranked evidence]
```

Both search paths are prefiltered to the canonical reference ID and content hash. This prevents evidence from unrelated policies from being used to support a claim. Aliases resolve to the canonical index entries while returning the requested source provenance.

The default vector search is exact cosine rather than ANN; BM25 provides lexical matches and native RRF combines rankings. Stop words are retained in the default FTS configuration. The top ten chunks are returned by default. An empty result or high similarity score is not a groundedness verdict.

## Run and configure

```bash
uv run --package dataset ikea-pipeline --index-only
```

The normal pipeline also builds the index after conversion. Index-only mode requires a complete manifest. Rebuilding replaces the table; it does not incrementally embed only changed documents.

The root [.env.example](https://github.com/KayvanShah1/claimlens/blob/main/.env.example) contains the defaults for chunking, embedding, FTS and retrieval. Model, tokenizer, dimensions and maximum input length must agree. Rebuild after changing model, chunking or FTS settings.

The first run downloads model resources into `data/models/fastembed/`, `data/models/huggingface/` and `data/models/nltk/`. Set `MODELS_DIR` to relocate them or override `EMBEDDING_CACHE_DIR`, `TOKENIZER_CACHE_DIR` and `NLTK_DIR` individually. An existing process-level `NLTK_DATA` takes precedence.

## Runtime usage

```python
from claimlens.reference.embeddings import embedding_model
from claimlens.retrieval import retrieve
from claimlens.settings import ReferenceSettings

config = ReferenceSettings()
model = embedding_model(config)
evidence = retrieve(config, "Items can be returned within 30 days", "IKEA-US-015", model)
```

Reuse the model instance across queries. The example ID must be present in the local manifest.

## Limitations

The sentence splitter may divide long lists, tables and numbered clauses. Exact line offsets are not retained. Evidence retrieval has not yet been evaluated against reviewed claim-level labels; relevant context can be missed or distributed across chunks. Claim verification remains a separate, planned stage.
