# Reference dataset

IKEA US customer-service documents provide realistic examples of eligibility rules, deadlines, exceptions, charges and FAQs. The dataset extends the standalone assessment; it is not required to use the checker.

## Preparation

```mermaid
flowchart LR
    A["Customer-service URLs"] --> B["Discovery and rendering"]
    B --> C["Content extraction"]
    C --> D["Canonical Markdown"]
    D --> E["Section-aware chunking"]
    E --> F["Local embeddings"]
    F --> G[("Hybrid search index")]
    B --> H["Source provenance"]
    D --> H
    H --> G
```

Firecrawl seeds bounded in-scope discovery; Playwright renders pages, expands FAQ controls and follows relevant main-content links. Cached snapshots are validated before reuse. BeautifulSoup and Markdownify retain substantive content, headings, lists, tables and links without LLM rewriting. Exact SHA-256 duplicates share a canonical document while retaining separate source records.

LlamaIndex splits sections using the BGE tokenizer, with room for heading context. FastEmbed generates local 384-dimensional vectors. LanceDB stores original passages, search text, source metadata and a native full-text index. Runtime search combines exhaustive cosine similarity and BM25 with RRF, filtered by canonical ID and document hash.

## Recorded snapshot

| Measure | Result |
| --- | ---: |
| Acquired sources | 300 |
| Distinct canonical Markdown documents | 299 |
| Exact duplicate documents | 1 |
| Indexed passages | 1,147 |
| Embedding dimensions | 384 |
| Median / p95 / max chunk tokens | 160 / 379 / 384 |
| Full-text coverage | 1,147/1,147 |
| Cached pipeline runtime | 80.12–87.37 s |

The recorded integrity review found matching hashes for all 300 HTML snapshots, canonical mappings for all sources and unique passage IDs covering all 299 canonical documents. Every stored passage occurred in its reference Markdown. Some HTTP-200 snapshots lacked substantive content and had to be reacquired; HTTP status alone is not a content-quality check.

## Performance

| Stage | Initial stage measurements (s) | Cached run 1 (s) | Cached run 2 (s) |
| --- | ---: | ---: | ---: |
| Discovery | 93.72 | Skipped | Skipped |
| Crawl / cache validation | 286.47 | 7.14 | 4.19 |
| Conversion | 6.83 | 4.51 | 4.31 |
| Chunking | 4.73 | 3.96 | 4.51 |
| Embedding and index write | 81.26 | 64.40 | 74.11 |
| Indexing total | 86.20 | 68.46 | 78.87 |
| Full pipeline | Unmeasured | 80.12 | 87.37 |

Initial measurements came from separate operations and include model download during indexing; do not sum them into a measured end-to-end runtime. Cached runs reused snapshots and model resources but rebuilt the index.

## Reproduction and limitations

See the [dataset package README](../dataset/README.md) for acquisition and rebuild commands and [configuration](../.env.example) for scope, chunking and model settings.

The 300-source cap limits coverage. Informational pages are included, dynamic answers may be incomplete, and linked warranty PDFs are not ingested. Hash validation establishes snapshot identity rather than policy completeness or current validity. Keep acquired content local and verify permission before redistribution. Indexed evaluation requires the pinned reference hashes.

For detailed integrity checks and acquisition design, see [Reference Data Preparation](https://github.com/KayvanShah1/claimlens/wiki/Reference-Data-Preparation). For indexing internals, see [Hybrid Retrieval and Evidence Selection](https://github.com/KayvanShah1/claimlens/wiki/Hybrid-Retrieval-and-Evidence-Selection).
