# IKEA US policy dataset

Collect customer-service policy pages using Firecrawl Map, render FAQs with Playwright and convert HTML into Markdown using BeautifulSoup and markdownify. Dataset dependencies live in this workspace member's own `pyproject.toml`.

## Existing data

[Original collection and acquisition scripts (Google Drive)](https://drive.google.com/drive/u/2/folders/1ZRXMbCkr-AECFOeJipx8jm6umPFjafiP)

The reference folder contains the original 150-source manifest, HTML archives, Markdown archive and reports. Copy `sources.json` and `ikea_us_raw_rendered.zip` into `data/ikea_policy/` from the repository root to preserve the existing document IDs. Convert without downloading again:

```bash
uv run --package dataset ikea-convert --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

## Collect or update

Use the existing `FIRECRAWL_API_KEY` in the root or dataset `.env` file. Only collect pages you are authorized to acquire.

```bash
uv run --package dataset ikea-crawl
uv run --package dataset playwright install chromium
uv run --package dataset ikea-download
uv run --package dataset ikea-convert
```

The crawler preserves IDs from the existing manifest and appends newly discovered URLs. A new Firecrawl map alone may not reproduce all curated URLs. The downloader saves browser-rendered HTML, skips existing HTML/metadata pairs and stops on errors; `--id IKEA-US-031 --force` retries one document. The converter also accepts `--id`. No summarization is performed. Review FAQ completeness against the source snapshots before using them as ground truth.

```text
data/ikea_policy/             # git-ignored
  sources.json
  raw/                        # HTML + JSON metadata
  markdown/                   # cleaned Markdown
  ikea_us_raw_rendered.zip    # optional existing archive
```

Inspect the detected workspace, resolved settings and relative paths:

```bash
uv run --package dataset python -m dataset.ikea_policy.config
```
