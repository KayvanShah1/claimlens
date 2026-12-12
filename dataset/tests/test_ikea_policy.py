import asyncio
import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.converter import convert_documents, convert_html
from dataset.ikea_policy.crawler import crawl, merge_sources, normalize_url, read_sources, save_sources
from dataset.ikea_policy.models import DiscoveredLink, DownloadMetadata, SourceRecord


class DatasetTests(unittest.TestCase):
    def test_scope_and_ids(self):
        with TemporaryDirectory() as directory:
            base = DatasetConfig(project_root=Path(directory), _env_file=None).base_url
        url = base + "faq/"
        self.assertEqual(normalize_url(url + "?x=1", base), url)
        self.assertIsNone(normalize_url("https://www.ikea.com/gb/en/customer-service/", base))
        rows = [SourceRecord(document_id="IKEA-US-002", url=url)]
        result = merge_sources(rows, [DiscoveredLink(url=url + "?x=1"), DiscoveredLink(url=base + "support/")], base)
        self.assertEqual([r.document_id for r in result], ["IKEA-US-002", "IKEA-US-003"])

    def test_manifest_round_trip(self):
        with TemporaryDirectory() as directory:
            config = DatasetConfig(project_root=Path(directory), _env_file=None)
            original = {"document_id": "IKEA-US-001", "url": config.base_url, "category": "General"}
            config.sources_path.write_text(json.dumps([original]), encoding="utf-8")
            records = read_sources(config)
            self.assertEqual(records[0].url, config.base_url)
            save_sources(config, records)
            self.assertEqual(json.loads(config.sources_path.read_text()), [original])

            metadata = DownloadMetadata(
                **records[0].model_dump(exclude_unset=True),
                final_url=config.base_url,
                http_status=200,
                retrieved_at=datetime.now(UTC),
                sha256="example",
            )
            self.assertEqual(DownloadMetadata.model_validate_json(metadata.model_dump_json()), metadata)

    def test_config_paths(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = DatasetConfig(project_root=root, _env_file=None)
            self.assertEqual(config.raw_dir, root / "data" / "ikea_policy" / "raw")
            self.assertTrue(config.raw_dir.is_dir())
            self.assertTrue(config.markdown_dir.is_dir())
            for mode in ("python", "json"):
                self.assertEqual(config.model_dump(mode=mode)["raw_dir"],
                                 str(Path("data/ikea_policy/raw")))
            self.assertTrue(config.sources_path.parent.is_dir())

    def test_preserves_faq(self):
        html = """<main><h1>Policy</h1><nav>Navigation</nav>
        <button aria-expanded="false">Can I return it?</button>
        <div hidden><p>Within 30 days.</p><ul><li>Receipt<ul><li>Original</li></ul></li></ul></div>
        <script>junk()</script></main>"""
        text = convert_html(html)
        for value in ("# Policy", "### Can I return it?", "Within 30 days.", "Original"):
            self.assertIn(value, text)
        for value in ("Navigation", "junk()"):
            self.assertNotIn(value, text)

    def test_bfs_and_cycles(self):
        with TemporaryDirectory() as directory:
            config = DatasetConfig(project_root=Path(directory), _env_file=None, max_depth=2)
            base = config.base_url
            save_sources(config, [SourceRecord(document_id="IKEA-US-001", url=base)])
            graph = {
                base: ["faq/", "faq/?tracking=1"],
                base + "faq/": [base, base + "support/"],
                base + "support/": [base],
            }
            frontiers = []

            async def fake_download(config, sources):
                frontiers.append([row.url for row in sources])
                for row in sources:
                    doc_id = row.document_id
                    links = "".join(f'<a href="{url}">Link</a>' for url in graph[row.url])
                    (config.raw_dir / f"{doc_id}.html").write_text(f"<main>{links}</main>", encoding="utf-8")
                    (config.raw_dir / f"{doc_id}.json").write_text("{}", encoding="utf-8")

            with patch("dataset.ikea_policy.download.download_sources", fake_download):
                rows = asyncio.run(crawl(config))
            self.assertEqual(frontiers, [[base], [base + "faq/"], [base + "support/"]])
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[-1].depth, 2)

    def test_exact_content_deduplication(self):
        with TemporaryDirectory() as directory:
            config = DatasetConfig(project_root=Path(directory), _env_file=None)
            for doc_id, text in [
                ("IKEA-US-001", "Within 30 days."),
                ("IKEA-US-002", "Within 30 days."),
                ("IKEA-US-003", "Within 60 days."),
            ]:
                (config.raw_dir / f"{doc_id}.html").write_text(
                    f"<main><h1>Returns</h1><p>{text}</p></main>", encoding="utf-8"
                )
            records = convert_documents(config)
            self.assertEqual(len(list(config.markdown_dir.glob("*.md"))), 2)
            self.assertEqual(records[1].canonical_document_id, "IKEA-US-001")
            self.assertEqual(records[2].canonical_document_id, "IKEA-US-003")
            self.assertEqual(
                json.loads(config.documents_path.read_text()),
                [r.model_dump(mode="json", exclude_unset=True) for r in records],
            )


if __name__ == "__main__":
    unittest.main()
