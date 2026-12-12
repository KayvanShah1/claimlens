import asyncio
import json

import pytest
from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.converter import convert_documents, convert_html
from dataset.ikea_policy.crawler import crawl, merge_sources, read_sources, save_sources
from dataset.ikea_policy.models import DiscoveredLink, SourceRecord
from dataset.ikea_policy.pipeline import run_pipeline
from rich.progress import Progress


def test_source_deduplication(tmp_path):
    config = DatasetConfig(project_root=tmp_path, _env_file=None)
    base = config.base_url
    original = {"document_id": "IKEA-US-002", "url": base + "faq/", "category": "General"}
    config.sources_path.write_text(json.dumps([original]), encoding="utf-8")

    rows = merge_sources(
        read_sources(config),
        [
            DiscoveredLink(url=base + "faq/?tracking=1#answer"),
            DiscoveredLink(url="https://www.ikea.com/gb/en/customer-service/"),
            DiscoveredLink(url=base + "support/"),
        ],
        base,
    )
    save_sources(config, rows)

    assert [row.document_id for row in rows] == ["IKEA-US-002", "IKEA-US-003"]
    assert json.loads(config.sources_path.read_text(encoding="utf-8"))[0] == original


def test_bfs_skips_visited_links(tmp_path, monkeypatch):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, max_depth=2)
    base = config.base_url
    save_sources(config, [SourceRecord(document_id="IKEA-US-001", url=base)])

    graph = {
        base: ["faq/", "faq/?tracking=1"],
        base + "faq/": [base, base + "support/"],
        base + "support/": [base],
    }
    frontiers = []

    async def fake_download(config, sources, *, on_progress=None):
        frontiers.append([row.url for row in sources])
        for row in sources:
            links = "".join(f'<a href="{url}">Link</a>' for url in graph[row.url])
            (config.raw_dir / f"{row.document_id}.html").write_text(f"<main>{links}</main>", encoding="utf-8")
            (config.raw_dir / f"{row.document_id}.json").write_text("{}", encoding="utf-8")
            if on_progress is not None:
                on_progress(1)

    monkeypatch.setattr("dataset.ikea_policy.download.download_sources", fake_download)
    with Progress(disable=True) as progress:
        rows = asyncio.run(crawl(config, progress=progress))
        assert progress.tasks[0].completed == progress.tasks[0].total == 3

    assert frontiers == [[base], [base + "faq/"], [base + "support/"]]
    assert len(rows) == 3
    assert rows[-1].depth == 2


def test_conversion_preserves_faq_and_deduplicates(tmp_path):
    config = DatasetConfig(project_root=tmp_path, _env_file=None)
    sources = [SourceRecord(document_id=f"IKEA-US-{i:03d}", url=f"{config.base_url}policy-{i}/") for i in range(1, 4)]
    save_sources(config, sources)

    for source, days in zip(sources, (30, 30, 60)):
        html = f"""<main><h1>Returns</h1><nav>Navigation</nav>
        <button aria-expanded="false">Can I return it?</button>
        <div hidden><p>Within {days} days.</p><ul><li>Receipt<ul><li>Original</li></ul></li></ul></div>
        <script>junk()</script></main>"""
        (config.raw_dir / f"{source.document_id}.html").write_text(html, encoding="utf-8")

    records = convert_documents(config)
    text = (config.markdown_dir / "IKEA-US-001.md").read_text(encoding="utf-8")

    assert "### Can I return it?" in text
    assert "Within 30 days." in text
    assert "Original" in text
    assert "Navigation" not in text
    assert "junk()" not in text
    assert len(list(config.markdown_dir.glob("*.md"))) == 2
    assert records[1].canonical_document_id == records[0].document_id
    assert records[2].canonical_document_id == records[2].document_id
    assert records[1].url == sources[1].url


def test_pipeline_shows_one_page_counter(tmp_path, monkeypatch):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, max_sources=1)
    save_sources(config, [SourceRecord(document_id="IKEA-US-001", url=config.base_url)])
    (config.raw_dir / "IKEA-US-001.html").write_text("<main><h1>Returns</h1><p>Policy.</p></main>", encoding="utf-8")
    (config.raw_dir / "IKEA-US-001.json").write_text("{}", encoding="utf-8")
    progress = Progress(disable=True)
    monkeypatch.setattr("dataset.ikea_policy.pipeline.Progress", lambda *args, **kwargs: progress)

    records = asyncio.run(run_pipeline(config))

    assert len(records) == 1
    assert len(progress.tasks) == 1
    assert progress.tasks[0].completed == progress.tasks[0].total == 1


def test_conversion_keeps_warranty_links_and_terms_breaks():
    html = """<main><h1>Limited warranty</h1>
    <p><strong>7. Returns<br></strong>7.1<strong> </strong>Bring your receipt.</p>
    <a href="/terms.pdf"><p>Full warranty terms</p><p>Open PDF</p></a>
    </main>"""

    text = convert_html(html, base_url="https://www.ikea.com/us/en/customer-service/")

    assert "**7. Returns**  \n7.1 Bring your receipt." in text
    assert "[Full warranty terms Open PDF](https://www.ikea.com/terms.pdf)" in text


def test_conversion_rejects_heading_only_snapshot():
    with pytest.raises(ValueError, match="Missing body content"):
        convert_html('<main><h1>Customer service</h1><div class="skeleton"></div></main>')
