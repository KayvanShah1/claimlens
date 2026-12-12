# IKEA US policy dataset

Firecrawl Map discovers customer-service URLs. Playwright renders pages concurrently, and a bounded breadth-first traversal discovers nested links. BeautifulSoup removes website chrome; markdownify converts policy text without rewriting it.

## Existing data

[Original collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

Copy the original `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` to preserve the 150 existing source IDs. Convert directly from the archive without network requests:

```bash
uv run --package dataset ikea-convert --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

To extend the existing collection, extract the rendered archive's HTML and JSON files into `data/ikea_policy/raw/` first.

## Acquisition

Set `FIRECRAWL_API_KEY` in the workspace `.env` file. Only acquire authorized customer-service pages.

```bash
uv run --package dataset playwright install chromium
uv run --package dataset ikea-crawl
uv run --package dataset ikea-convert
```

An existing manifest is the seed frontier; otherwise Firecrawl Map generates it. The crawler follows in-scope main-content links breadth-first, preserves IDs, and skips visited URLs. Defaults: depth 3 beyond the seed frontier, up to 300 sources (existing IDs are retained), five concurrent browser pages. Settings are configurable in `.env`. The crawler saves each frontier before downloading so reruns resume from existing HTML/metadata pairs.

For targeted acquisition, use the existing downloader:

```bash
uv run --package dataset ikea-download --id IKEA-US-031 --force
```

The three public functions (`crawl`, `download_sources`, `convert_documents`) can also be called directly from Python or notebooks. No CLI is needed for internal helpers. Source, download and converted-document metadata use Pydantic models defined in `models.py`; the JSON files retain their existing flat structure and additional manifest fields.

## Local output

```text
data/ikea_policy/             # git-ignored
  sources.json               # discovered URLs and metadata
  raw/                        # rendered HTML + JSON metadata
  markdown/                   # one file per exact cleaned-content hash
  documents.json             # source IDs mapped to canonical Markdown files
  ikea_us_raw_rendered.zip    # optional existing archive
```

URL deduplication happens before acquisition. Exact Markdown duplicates share a canonical file; every source ID and URL remains in the manifest/index. Similar but nonidentical policies are kept. Conversion rebuilds the index for the selected input (archive or raw folder); use the complete corpus when deduplicating. Review FAQ completeness against snapshots before treating documents as ground truth.

Inspect settings with:

```bash
uv run --package dataset python -m dataset.ikea_policy.config
```
