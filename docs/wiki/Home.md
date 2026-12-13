# ClaimLens

ClaimLens is a prototype for checking whether an AI-generated answer is supported by its reference document. The current implementation prepares a real-world policy corpus and retrieves relevant evidence; the claim-level checker is the next stage.

## System overview

```mermaid
flowchart LR
    A[Source policies] --> B[Prepare references]
    B --> C[(Search index)]
    D[AI answer] -.-> E[Claim verification]
    C --> F[Hybrid evidence retrieval]
    F -.-> E
    E -.-> G[Verdicts and evidence]
```

Dashed connections represent planned verification functionality.

| Area | Scope |
| --- | --- |
| Dataset | Discovery, rendering, Markdown conversion, deduplication |
| Indexing | Section-aware chunking, local embeddings, persistent full-text and vector storage |
| Retrieval | Reference-scoped hybrid search |
| Verification and evaluation | Planned claim extraction, NLI and evaluation against reviewed examples |

## Reading guide

- [Dataset](Dataset.md): data collection, provenance, setup and recovery.
- [Indexing](Indexing.md): chunking, local inference and evidence retrieval.
- [Pipeline timings](Pipeline-timings.md): observed execution times and measurement caveats.
- [Repository](https://github.com/KayvanShah1/claimlens): installation, configuration and tests.
