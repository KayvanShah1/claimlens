# Measured pipeline timings

| Stage | Time taken on first run | Time taken on rerun |
| --- | ---: | ---: |
| Firecrawl discovery | 1 min 33.72 s | Skipped |
| Crawl | 4 min 46.47 s | 7.14 s |
| Markdown conversion | 6.83 s | 4.51 s |
| Chunking | 4.73 s | 3.96 s |
| Embedding and index write | 1 min 21.26 s | 1 min 4.40 s |
| Indexing total | 1 min 26.20 s | 1 min 8.46 s |
| **Full pipeline** | — | **1 min 20.12 s** |

## Note
- Timings come from stage timestamps and recorded operation durations in `logs/claimlens.log`.
- The first-run stages came from separate runs. 
- The first index build included the embedding model download, and the rerun reused HTML and models.
