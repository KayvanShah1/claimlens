# IKEA US policy dataset

Real customer-service documents covering returns, delivery, warranties, services and FAQs. The pipeline preserves source provenance and prepares a searchable reference corpus without rewriting policy text with an LLM.

```mermaid
flowchart LR
    subgraph Acquisition
        A[Discover URLs] --> B[Render pages]
        B --> C[Clean and deduplicate]
    end
    subgraph Indexing
        D[Section-aware chunks] --> E[Local embeddings]
        E --> F[(LanceDB)]
    end
    C --> D
```

## Run

Set a nonempty `FIRECRAWL_API_KEY` in the root `.env` for every pipeline mode. After setting up the workspace and Chromium, run from the repository root:

```bash
uv run --package dataset ikea-pipeline
```

| Option | Purpose |
| --- | --- |
| `--index-only` | Rebuild from existing Markdown |
| `--archive <zip>` | Convert and index saved HTML |
| `--refresh-map` | Refresh URL discovery before acquisition |

Existing valid HTML snapshots and source IDs are reused. The first indexing run downloads local model resources.

## Reference collection

[Original 150-source collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Place the original manifest and HTML archive in `data/ikea_policy/`. See [acquisition and setup](../docs/wiki/Dataset.md) for instructions.

## Documentation

[Dataset architecture](../docs/wiki/Dataset.md) · [Indexing and retrieval](../docs/wiki/Indexing.md) · [Pipeline timings](../docs/wiki/Pipeline-timings.md)

```bash
uv run --all-packages pytest dataset/tests
```
