# IKEA US policy dataset

Reference documents for testing whether customer-support answers are grounded in a policy. IKEA's US customer-service pages provide realistic examples of eligibility rules, deadlines, exceptions, fees and related FAQs.

The pipeline acquires rendered pages, retains source metadata and converts the policy content into Markdown. It does not summarize or rewrite policy statements with an LLM.

## Architecture

```mermaid
flowchart TD
    P["pipeline.py"] --> C["DatasetConfig"]
    C --> M{"Existing manifest?"}
    M -->|No or refresh requested| F["Firecrawl Map"]
    M -->|Yes| S["Load sources.json"]
    F --> U["Normalize, filter and deduplicate URLs"]
    S --> U
    U --> B["BFS frontier"]
    B --> D["Playwright worker pool"]
    D --> R["Rendered HTML + metadata"]
    R --> L["Extract in-scope main-content links"]
    L -->|New URLs within bounds| B
    R -->|Traversal complete| X["converter.py"]
    Z["Existing HTML ZIP"] -->|Offline mode| X
    X --> H["BeautifulSoup: remove boilerplate"]
    H --> K["Markdown conversion"]
    K --> Q["SHA-256 content deduplication"]
    Q --> O["Markdown files + documents.json"]
```

### Discovery and acquisition

Firecrawl Map seeds the traversal using the customer-service root and queries for FAQs, knowledge articles, returns and claims, services and terms and conditions. URLs must use HTTPS, match `www.ikea.com` and remain within `/us/en/customer-service/`. Queries and fragments are removed; non-HTML file extensions are excluded. Nested links are extracted from main content rather than crawling the entire website.

Existing source IDs are retained. New URLs receive sequential IDs, and each frontier is saved to `sources.json` before acquisition. BFS is bounded by depth and source count; existing manifest entries are retained even when they exceed the configured limit.

```mermaid
flowchart TD
    A["Current BFS frontier"] --> B{"Valid cached HTML and metadata?"}
    B -->|Yes| H["Reuse snapshot"]
    B -->|No| C["Pending queue"]
    C --> D["Concurrent Playwright workers"]
    D --> E["Navigate and wait for policy content"]
    E --> F["Expand FAQ panels"]
    F --> G["Save validated body HTML and metadata"]
    G --> I["Extract new in-scope links"]
    H --> I
    I --> J{"New links and crawl budget remaining?"}
    J -->|Yes| A
    J -->|No| K["Finish acquisition"]
```

Workers share a browser context and acquire pages independently, with a delay between requests per worker. The downloader waits for main content, a configurable render delay, disappearance of visible loading skeletons and substantive text. It expands visible FAQ controls and removes scripts and stylesheets from the saved body. Cached snapshots are checked through the same conversion validation before reuse.

An acquisition error stops the current run; completed snapshots and the saved manifest support resuming. TaskGroup joins or cancels workers before closing the browser context.

### Conversion and provenance

BeautifulSoup selects the main policy body and removes navigation, footer, privacy banners and other boilerplate. FAQ headings and answers, terms, lists, tables and hyperlinks are retained. Markdownify converts the cleaned HTML; relative links are resolved against the source URL. Heading-only and empty snapshots are rejected.

```mermaid
flowchart LR
    A["Rendered HTML"] --> B["Policy body extraction"]
    B --> C["Clean Markdown"]
    C --> D["SHA-256 hash"]
    D --> E{"Identical content seen?"}
    E -->|No| F["Save canonical Markdown"]
    E -->|Yes| G["Reuse canonical ID"]
    F --> H["documents.json"]
    G --> H
    I["sources.json"] --> H
```

Exact duplicates share a canonical Markdown file, while every converted source retains its ID and available source metadata in the index. Similar but nonidentical policies are kept. Download metadata includes the original source fields, final URL, HTTP status, retrieval timestamp and raw HTML hash. The document index records canonical IDs, Markdown hashes and relative file paths.

## Setup and execution

From the repository root:

```bash
uv sync --all-packages
uv run --package dataset playwright install chromium
```

On Windows, the existing headless-only setup script is an alternative:

```powershell
.\scripts\playwright-setup.ps1
```

It installs only the Chromium headless shell. Install full Chromium using the command above if running with `HEADLESS=false`. If the Windows terminal has Unicode encoding issues, set `$env:PYTHONIOENCODING = "utf-8"` before running.

Set `FIRECRAWL_API_KEY` in the root `.env` for new discovery. Acquire only authorized customer-service pages.

```bash
uv run --package dataset ikea-pipeline
```

Use `--refresh-map` to refresh Firecrawl discovery. Otherwise the existing manifest is reused.

### Convert existing data offline

[Original collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Copy the original `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` to preserve the 150 original source IDs. Convert without network requests:

```bash
uv run --package dataset ikea-pipeline --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

To extend the original collection instead, extract the HTML and JSON files into `data/ikea_policy/raw/` before running the acquisition pipeline.

## Configuration

`DatasetConfig` inherits shared Pydantic settings from `cl_utils`. Optional root `.env` overrides:

```dotenv
MAP_LIMIT=300
MAX_DEPTH=3
MAX_SOURCES=300

HEADLESS=true
# MAX_CONCURRENCY=5
REQUEST_DELAY=1.5
RENDER_WAIT_SECONDS=3
TIMEOUT_MS=60000

LOGGING__LEVEL=INFO
LOGGING__CONSOLE_ENABLED=true
LOGGING__FILE_ENABLED=false
```

Concurrency defaults to the CPU count available to the process (falling back to the system count, then one worker). Set a lower value if browser resource usage or request volume becomes excessive. `MAP_LIMIT` applies to each Firecrawl Map query. Depth is measured from the seed frontier for the current run.

Inspect the effective settings without exposing the API key:

```bash
uv run --package dataset python -m dataset.ikea_policy.config
```

The shared logger reports discovery, BFS depth, download counts, conversion results, operation IDs and elapsed time. Enable `DEBUG` for per-document details and file logging to retain logs locally.

## Local outputs

```text
data/ikea_policy/
  sources.json              # Source manifest
  raw/
    IKEA-US-001.html        # Rendered body HTML
    IKEA-US-001.json        # Download metadata
  markdown/
    IKEA-US-001.md          # Canonical reference document
  documents.json            # Source-to-canonical document index
  ikea_us_raw_rendered.zip  # Optional original archive
logs/
  claimlens.log             # Optional rotating log
```

## Modules

| Module | Responsibility |
| --- | --- |
| `pipeline.py` | Single entry point; acquisition and conversion orchestration |
| `config.py` | Dataset-specific settings |
| `crawler.py` | Firecrawl discovery, URL scope, manifest and BFS |
| `download.py` | Concurrent rendering, FAQ expansion and snapshot validation |
| `boilerplate.py` | Policy body extraction and HTML cleanup |
| `converter.py` | Markdown conversion and exact deduplication |
| `models.py` | Pydantic source, download and document metadata |

The internal functions `crawl`, `download_sources` and `convert_documents` remain available for direct Python or notebook use.

## Tests and limitations

```bash
uv run --all-packages pytest dataset/tests
```

Tests cover source-ID preservation, URL deduplication, BFS cycle handling, FAQ preservation, exact-content deduplication, warranty links, terms formatting and rejection of heading-only snapshots.

- URL scope is not semantic policy classification; some customer-service pages may be informational rather than policy documents.
- The content check detects empty or heading-only snapshots but cannot guarantee that every policy clause or dynamic FAQ answer was captured. Review reference documents against the snapshots before constructing evaluation cases.
- Links to warranty PDFs are retained, but linked PDF text is not acquired or converted.
- Conversion rebuilds the index from the selected raw directory or archive. Use the complete corpus for deduplication; unrelated older Markdown files may remain after a partial conversion.
- The original 150-source archive is a starting collection, not the final count of the expanded dataset. The generated manifest and index are the authoritative local counts.
- Raw and converted documents are git-ignored. Acquisition permission does not establish redistribution rights.
