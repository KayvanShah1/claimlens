# IKEA US policy dataset

Firecrawl Map discovers customer-service URLs. Playwright renders pages concurrently, and a bounded breadth-first traversal discovers nested links. BeautifulSoup removes website chrome; markdownify converts policy text without rewriting it.

## Run the pipeline

Set `FIRECRAWL_API_KEY` in the workspace `.env` file. Only acquire authorized customer-service pages.

```bash
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

An existing manifest is the seed frontier; otherwise Firecrawl Map generates it. The crawler preserves source IDs, follows in-scope links breadth-first and reuses existing HTML/metadata pairs with nonempty policy content. Empty or incomplete cached pages are downloaded again. Use `--refresh-map` to refresh Firecrawl discovery. Defaults: depth 3 beyond the seed frontier, up to 300 sources, and one concurrent worker per CPU available to the process (falling back to the system CPU count, then one worker). Workers pick up the next page as soon as they finish and the request delay has elapsed.

Playwright settings can be overridden in the root `.env`:

```dotenv
HEADLESS=true
# Optional override; omit to use the available CPU count.
# MAX_CONCURRENCY=5
REQUEST_DELAY=1.5
RENDER_WAIT_SECONDS=3
TIMEOUT_MS=60000
```

Set `HEADLESS=false` to inspect the browser during acquisition. After the main element appears, pages wait three seconds by default, then wait for visible loading skeletons to disappear and policy text to appear before expanding FAQs and saving HTML. Acquisition rejects snapshots that would convert to empty Markdown. On success, failure or cancellation, workers finish cleanup before their browser context and Chromium close. Chromium installation remains a separate setup step.

## Existing data

[Original collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Copy the original `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` to preserve the 150 existing source IDs. Convert the archive without network requests:

```bash
uv run --package dataset ikea-pipeline --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

To extend the original collection instead, extract the HTML and JSON files into `data/ikea_policy/raw/` before running the pipeline.

## Local output

```text
data/ikea_policy/
  sources.json               # discovered URLs and metadata
  raw/                       # rendered body HTML + JSON metadata (older snapshots may be full pages)
  markdown/                  # one file per exact cleaned-content hash
  documents.json             # source IDs mapped to canonical Markdown files
  ikea_us_raw_rendered.zip   # optional existing archive
logs/
  claimlens.log
```

Exact duplicates share a canonical Markdown file while all source IDs and URLs remain in the index. Similar but nonidentical policies are kept. Convert the complete corpus when deduplicating. Review FAQ completeness against snapshots before treating documents as ground truth.

The converter keeps policy text, terms, tables and FAQ answers from the rendered content. It rejects heading-only snapshots, resolves relative links and preserves links to warranty PDFs. Linked PDFs are separate sources and their text is outside this conversion.

New snapshots save the rendered body after expanding FAQs. Scripts and stylesheet tags are removed from the saved copy. Existing full-page snapshots are reused.

Settings and logging are shared through `cl_utils`. Interactive runs show one cumulative acquisition counter across all crawl depths (cached pages count as acquired; the total increases as BFS discovers URLs). The console still shows stage summaries, warnings and errors above the bar. Use `LOGGING__LEVEL=INFO` for normal runs and `DEBUG` for per-document download and duplicate details. Non-interactive runs use logs only. The pipeline logs its operation ID and elapsed time.

The internal functions `crawl`, `download_sources` and `convert_documents` remain available for direct Python or notebook use without individual CLI commands.
