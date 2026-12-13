# IKEA data preparation and index integrity

[All reports](README.md) · [Acquisition design](../dataset-architecture.md) · [Index design](../indexing.md)

The 12–13 December 2026 runs produced **300 rendered sources, 299 distinct Markdown documents and 1,147 indexed passages**. The validation runs reused this snapshot. All 942 files under `data/ikea_policy/` and `data/indexes/ikea_policy/` matched the pre-validation hash inventory.

## Acquisition and conversion

| Stage | Observed result | Check |
| --- | --- | --- |
| Discovery | 1 root URL and 163 Firecrawl results | The first crawl frontier contained 164 sources. |
| Link traversal | 136 new URLs at depth one | The crawl reached the 300-source cap. All 300 manifest URLs are distinct. |
| Rendering | 300 HTML files and 300 metadata files | All 300 metadata records report rendered pages and HTTP 200. Four final URLs differ from the requested URLs. |
| Raw integrity | 300/300 HTML hashes matched | Each snapshot was compared with the SHA-256 in its metadata. |
| Conversion | 300 source entries and 299 Markdown files | Every source resolved to a canonical file with the expected Markdown hash. |
| Deduplication | One exact duplicate | `IKEA-US-245` resolves to `IKEA-US-244`. A search for the alias retains the requested source ID and URL. |

Discovery was limited to IKEA US English customer-service pages. Playwright rendered the pages and expanded available FAQ controls. BeautifulSoup removed boilerplate, then Markdownify converted the retained body. The converter deduplicated identical Markdown by SHA-256. It preserved separate source records for aliases.

**Cache repairs mattered.** The crawler rejected cached snapshots for `IKEA-US-171`, `173` and `213` because they lacked policy content. A failed attempt on `171` was followed by a successful run with 297 cached pages and three downloads. A separate check found no substantive content in `IKEA-US-008`. The repair logs record a new render, and the later retrieval check found the expected evidence in that document. HTTP success alone was insufficient to validate the page body.

## Measured pipeline times

Times are in seconds. The first column combines the earliest measured stages from separate operations. Only the two cached columns have measured end-to-end durations. Both cached runs reused all 300 HTML snapshots and the model cache, then performed conversion and indexing.

| Stage | Initial stage measurements | Cached run at 03:34 IST | Verification run at 15:08 IST |
| --- | ---: | ---: | ---: |
| Firecrawl discovery | 93.72 | Skipped | Skipped |
| Crawl or cache validation | 286.47 | 7.14 | 4.19 |
| Markdown conversion | 6.83 | 4.51 | 4.31 |
| Chunking | 4.73 | 3.96 | 4.51 |
| Embedding and index write | 81.26 | 64.40 | 74.11 |
| **Indexing total** | **86.20** | **68.46** | **78.87** |
| **Full pipeline** | Unmeasured | **80.12** | **87.37** |

Indexing total includes chunking, embedding, writing and finalization. Full pipeline time includes indexing. Stage times use differences between log events, while totals use recorded operation durations. The first index build included model download. Cached indexing accounted for about 85% and 90% of the two complete runs.

## Chunking, embeddings and search

| Item | Configuration or measured value |
| --- | --- |
| Section splitting | LlamaIndex Markdown parser and sentence splitter, with BGE tokenization and room reserved for heading ancestry |
| Token budget | 384 tokens including search context, 32-token overlap setting, 512-token model limit |
| Search text length | 18 minimum, 160 median, 379 p95, 384 maximum, 194.7 mean tokens |
| Chunks per canonical document | 1 median, 3.84 mean, 74 maximum. 189 of 299 documents fit in one chunk. |
| Embedding | `BAAI/bge-small-en-v1.5` through FastEmbed and CPU ONNX, batch size 64, 8 threads |
| Vector storage | 1,147 finite 384-dimensional Float32 vectors in LanceDB table `policy_chunks` |
| Full-text index | 1,147 indexed rows, zero unindexed. English stemming and positions enabled, stop words retained. |
| Search | Exhaustive cosine similarity and BM25 on `search_text`, fused by reciprocal rank fusion (RRF), default limit 10 |

A read-only scan found 1,147 unique chunk IDs covering all 299 canonical documents. Every stored document hash matched its Markdown, and every passage's `text` occurred in that document. The search field adds heading ancestry. Verification cites the original passage text so a generated heading cannot serve as evidence.

The post-build smoke check returned the expected evidence for `IKEA-US-010` (three hits), `IKEA-US-245` (one hit through `244`) and `IKEA-US-008` (two hits). The log also records LanceDB warnings about future automatic score-column selection. The integrity summary passed.

## Limits and provenance

The source cap limits coverage. In-scope pages include informational content, and dynamically rendered answers may still be incomplete. Linked warranty PDFs were retained as links only. A hash match establishes snapshot identity, not completeness or current policy validity. The evaluation uses the pinned local snapshots.

- `logs/claimlens.log` supplies the discovery, crawl, repair and stage timestamps. The first measured index operation was `33d68225f869`.
- `logs/dataset-e2e.log` and `logs/pipeline-verification.log` record the complete runs `9c9ef6caa1fb` and `2bcb61c61a76`. [Earlier timing notes](../pipeline-timings.md) cover the initial stages and first cached run.
- `logs/repair-008.log`, `logs/repair-008-full.log` and `logs/index-verification.log` record repairs and the index smoke check.
- The source and document manifests, raw metadata, LanceDB table and `var/validation/assets-before.json` support the counts and integrity checks. These measurements required read access only.
