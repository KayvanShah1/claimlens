# Dataset preparation

The IKEA US policy dataset is a local reference corpus for ClaimLens. This workspace package is separate from claim verification.

## Existing collection

The original 150-source inventory was assembled from Firecrawl Map queries and curated nested support links. Preserve the original `sources.json` so document IDs do not change. The existing rendered archive is preferred over HTTP-only HTML. No policy text or generated archives are tracked in Git.

Run from the repository root. Put the existing archives and manifest in `data/ikea_policy/`, or import the manifest:

```bash
uv run --package dataset python -m dataset.ikea_policy.crawler --seed /path/to/sources.json
uv run --package dataset python -m dataset.ikea_policy.converter --archive data/ikea_policy/ikea_us_raw_rendered.zip
```

## Acquire or extend the corpus

Use only with permission to collect the source pages. No access-control bypass is implemented.

```bash
# Optional: FIRECRAWL_API_KEY must be set for URL mapping.
uv run --package dataset python -m dataset.ikea_policy.crawler --map
# Optional: discover nested links from local snapshots.
uv run --package dataset python -m dataset.ikea_policy.crawler --archive data/ikea_policy/ikea_us_raw_rendered.zip
uv run --package dataset python -m dataset.ikea_policy.download --limit 3
# Optional dynamic rendering (Chromium installation required).
uv run --package dataset playwright install chromium
uv run --package dataset python -m dataset.ikea_policy.render --id IKEA-US-031
uv run --package dataset python -m dataset.ikea_policy.converter
```

The download and render modules accept `--id` for targeted retries. Conversion preserves the supplied content instead of summarizing. It selects main content, removes structural boilerplate, promotes accordion questions to headings, and retains paragraph/list structure. It does not certify that JavaScript loaded every FAQ answer. Check the conversion report and compare important policy sections with the rendered snapshots.

The prior Colab notebook's ZIP conversion, Playwright rendering, and targeted retry logic are incorporated into these modules. The original notebook, with Colab paths and embedded outputs, is not checked in.

```text
data/ikea_policy/             # Git-ignored; created on demand
  sources.json
  raw/                        # original HTTP bytes + metadata
  rendered/                   # browser HTML + metadata
  markdown/                   # cleaned reference documents
  reports/                    # stage reports
  ikea_us_raw.zip
  ikea_us_raw_rendered.zip
  ikea_us_markdown.zip
```

Set `CLAIMLENS_DATA_DIR` to override the default repository data directory. The existing 150-source manifest is an input, not a fixed output of Firecrawl; a fresh map may return different links.
