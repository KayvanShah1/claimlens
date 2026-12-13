# Reference dataset

IKEA's US customer-service pages provide realistic policy language: eligibility, deadlines, fees, exceptions and FAQs. The corpus is intended for evaluating groundedness, not training an assistant or reproducing the entire website.

## Acquisition and indexing

```mermaid
flowchart TD
    A[Customer-service URLs] --> B[Discover and filter]
    B --> C[Render pages concurrently]
    C --> D[(HTML snapshots)]
    C --> E{New in-scope links?}
    E -->|Within crawl budget| C
    D --> F[Extract policy content]
    G[Saved HTML archive] --> F
    F --> H[Convert and deduplicate]
    H --> I[(Canonical Markdown and provenance)]
    I --> J[Build reference index]
```

Firecrawl Map seeds a bounded breadth-first traversal of HTTPS URLs under `www.ikea.com/us/en/customer-service/`. Query strings and fragments are removed; related support links are discovered in main content. Existing source IDs are preserved, and each frontier is saved before acquisition.

Playwright workers share a browser context, render pages concurrently and expand visible FAQ panels. The downloader waits for substantive content and loading indicators to clear. Each successful snapshot is retained with its metadata. A failed run can resume using validated snapshots rather than redownloading everything.

## Document preparation

```mermaid
flowchart LR
    A[Rendered HTML] --> B[Remove boilerplate]
    B --> C[Preserve policy structure]
    C --> D[Markdown]
    D --> E{Exact duplicate?}
    E -->|No| F[Canonical document]
    E -->|Yes| G[Reference existing document]
    F --> H[(Document manifest)]
    G --> H
```

BeautifulSoup and Markdownify preserve FAQ answers, headings, lists, tables, terms and links. Relative links are resolved against the source URL. Empty or heading-only snapshots are rejected. Exact SHA-256 matches share a canonical document; similar but distinct policies remain separate.

The source manifest records URL and discovery metadata. Raw snapshot metadata records the final URL, HTTP status, retrieval time and HTML hash. The document manifest maps each source ID to a canonical Markdown file and content hash.

## Run locally

```bash
uv sync --all-packages
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

Set `FIRECRAWL_API_KEY` in the root `.env` for every pipeline mode. The Windows setup script `scripts/playwright-setup.ps1` installs only the Chromium headless shell; use full Chromium for `HEADLESS=false`. If the terminal cannot encode log output, set `$env:PYTHONIOENCODING="utf-8"` in PowerShell.

### Existing collection

[Original collection and scripts](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Copy `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` to preserve the original 150 IDs. Run:

```bash
uv run --package dataset ikea-pipeline --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

For a normal crawl using existing snapshots, extract the HTML and JSON into `data/ikea_policy/raw/`. Use `--refresh-map` to rediscover seed URLs, or `--index-only` to skip acquisition and conversion. Archive and index-only modes may download missing model resources.

## Configuration and outputs

Defaults and overrides are in the repository's [.env.example](https://github.com/KayvanShah1/claimlens/blob/main/.env.example). The crawl is bounded by `MAX_DEPTH` and `MAX_SOURCES`; `MAP_LIMIT` applies per discovery query. Concurrency defaults to the available CPU count. Request delay applies per worker, not globally. Lower concurrency to reduce browser load or request volume.

```bash
uv run --package dataset python -m dataset.ikea_policy.config
```

| Location | Contents |
| --- | --- |
| `data/ikea_policy/sources.json` | Source IDs and URLs |
| `data/ikea_policy/raw/` | HTML snapshots and metadata |
| `data/ikea_policy/markdown/` | Canonical references |
| `data/ikea_policy/documents.json` | Source-to-canonical mapping |
| `data/indexes/ikea_policy/` | Search index |
| `data/models/` | Cached local models and tokenizers |
| `logs/` | Optional rotating logs |

The dataset package owns acquisition and persistent indexing. Common reference utilities and runtime search live in ClaimLens. The shared logger records operation IDs, timings and stage counts.

## Limitations

- URL scope is not semantic policy classification; some pages are informational.
- Content validation cannot guarantee all dynamic FAQ answers or clauses were captured.
- Linked PDFs are not ingested; their links are retained.
- Conversion rebuilds the manifest from the selected input; stale unreferenced Markdown files may remain.
- The original 150-source archive is not the final expanded corpus count. Use the current manifests.
- Source content remains local and git-ignored; acquisition permission does not imply redistribution rights.
