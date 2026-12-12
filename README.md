# ClaimLens

Claim-level groundedness verification for AI-generated answers.

Customer-support assistants often answer from policy documents but may introduce conditions, promises or exceptions that the source never states. ClaimLens aims to distinguish supported claims from unsupported ones using the supplied reference text.

Built for the [Grounded or not assessment](docs/brief.md).

## Approach

```mermaid
flowchart LR
    A[IKEA US customer-service pages] --> B[Reference dataset preparation]
    B --> C[Reference Markdown]
    C --> I[Section-aware index]
    I --> D[Claim-level checker - planned]
    E[AI-generated answer] --> D
    D --> F[Per-claim verdicts]
```

Dataset preparation and reference indexing are implemented. Claim extraction and groundedness verification are the next stage.

## Reference dataset

The [IKEA US policy dataset](dataset/README.md) provides realistic reference documents containing returns, delivery, service, warranty and FAQ information. The acquisition pipeline retains source provenance and converts rendered HTML into Markdown without LLM rewriting.

```bash
uv sync --all-packages
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

Set `FIRECRAWL_API_KEY` in the root `.env` when discovering new seed URLs. An existing manifest can be reused, or an existing HTML archive can be converted offline. See the [dataset quick start](dataset/README.md) for acquisition commands and [dataset architecture](docs/dataset.md) for implementation, configuration and limitations.

## Reference indexing

Set `NLTK_DATA` as described in [indexing and retrieval](docs/indexing.md#run), then run:

```bash
uv run claimlens-index
```

The first run downloads the BGE embedding model and tokenizer into `data/models/`.

## Project structure

```text
src/claimlens/    # Reference indexing and planned checker
dataset/          # Reference dataset acquisition and conversion
cl_utils/         # Shared settings, logging and operation timing
scripts/          # Environment setup
docs/             # Assessment brief and technical documentation
```

## Tests

```bash
uv run --all-packages pytest
```

The dataset tests cover URL deduplication, bounded traversal, FAQ and terms preservation, content deduplication and rejection of heading-only snapshots. Acquired documents and logs remain local and are git-ignored; permission to acquire content does not imply permission to redistribute it.
