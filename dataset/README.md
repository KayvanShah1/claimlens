# IKEA US policy dataset

Reference documents for ClaimLens, collected from IKEA's US customer-service pages. The pipeline preserves source metadata and converts rendered HTML into Markdown without LLM rewriting.

```mermaid
flowchart LR
    A[Firecrawl Map] --> B[BFS discovery]
    B --> C[Playwright]
    C --> D[HTML cleanup]
    D --> E[Markdown and deduplication]
    E --> F[Section-aware chunks]
    F --> G[FastEmbed + LanceDB]
```

## Quick start

From the repository root, set `FIRECRAWL_API_KEY` in `.env` and run. Pydantic requires a nonempty key when loading configuration for every pipeline mode.

```bash
uv sync --all-packages
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

On Windows, `scripts/playwright-setup.ps1` provides a headless-only setup alternative. Existing valid snapshots and source IDs are reused. Use `--refresh-map` to repeat Firecrawl discovery. The first indexing run downloads model and tokenizer resources into `data/models/`.

## Existing dataset

[Original collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Copy `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` to preserve the original 150 source IDs. Convert the archive and index it without crawling:

```bash
uv run --package dataset ikea-pipeline --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

To extend the collection, extract the HTML and JSON into `data/ikea_policy/raw/` and run the normal pipeline.

To rebuild from the existing Markdown and manifest, without crawling or conversion:

```bash
uv run --package dataset ikea-pipeline --index-only
```

The archive and index-only modes may still download missing model resources on first use.

## Outputs

```text
data/ikea_policy/
  sources.json
  raw/
  markdown/
  documents.json
data/indexes/ikea_policy/
  policy_chunks.lance/
data/models/
  fastembed/
  huggingface/
  nltk/
```

Acquired documents and logs remain local and are git-ignored.

## Tests

```bash
uv run --all-packages pytest dataset/tests
```

See [dataset architecture](../docs/dataset.md), [indexing and retrieval](../docs/indexing.md) and [configuration defaults](../.env.example).
