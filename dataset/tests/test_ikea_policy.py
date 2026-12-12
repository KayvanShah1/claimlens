import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.converter import convert_html
from dataset.ikea_policy.crawler import merge_sources, normalize_url


class DatasetTests(unittest.TestCase):
    def test_scope_and_ids(self):
        with TemporaryDirectory() as directory:
            base = DatasetConfig(project_root=Path(directory), _env_file=None).base_url
        url = base + "faq/"
        self.assertEqual(normalize_url(url + "?x=1", base), url)
        self.assertIsNone(normalize_url("https://www.ikea.com/gb/en/customer-service/", base))
        rows = [{"document_id": "IKEA-US-002", "url": url}]
        result = merge_sources(rows, [{"url": url + "?x=1"}, {"url": base + "support/"}], base)
        self.assertEqual([r["document_id"] for r in result], ["IKEA-US-002", "IKEA-US-003"])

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


if __name__ == "__main__":
    unittest.main()
