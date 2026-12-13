# ClaimLens

Claim-level groundedness verification for AI-generated answers.

An AI support assistant can give a convincing answer while changing a return deadline, overlooking an exception or inventing a refund policy. ClaimLens is designed to check individual claims against the reference document and identify the evidence behind each verdict.

Built for the [Grounded or not assessment](docs/brief.md).

## Approach

```mermaid
flowchart TD
    subgraph Preparation["Reference preparation"]
        A[Policy documents] --> B[Section-aware chunks]
        B --> C[(Reference index)]
    end
    subgraph Verification["Answer verification · planned"]
        D[AI-generated answer] --> E[Extract claims]
        E --> F[Retrieve evidence]
        F --> G[Verify claims]
        G --> H[Claim-level verdicts]
    end
    C --> F
```

The reference pipeline and hybrid retrieval are implemented. Claim extraction, verification and evaluation are in development.

## Quick start

Prepare the [IKEA US policy dataset](dataset/README.md) and its search index locally:

```bash
uv sync --all-packages
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

Set `FIRECRAWL_API_KEY` in the root `.env` for every pipeline mode. Existing valid snapshots are reused. If you already have the converted corpus, run `uv run --package dataset ikea-pipeline --index-only`.

## Technology

| Layer | Stack |
| --- | --- |
| Acquisition | Firecrawl, Playwright, BeautifulSoup, Markdownify |
| Reference processing | LlamaIndex, FastEmbed, BGE-small |
| Retrieval | LanceDB, BM25, exact cosine search, reciprocal rank fusion |

## Documentation

[Dataset](dataset/README.md) · [Architecture and design](docs/wiki/Home.md) · [Pipeline timings](docs/wiki/Pipeline-timings.md) · [Configuration](.env.example)

```bash
uv run --all-packages pytest
```
