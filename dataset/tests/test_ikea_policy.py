import unittest

from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.converter import convert_html
from dataset.ikea_policy.crawler import merge_sources, normalize_url


class DatasetTests(unittest.TestCase):
    def test_scope_and_ids(self):
        base = DatasetConfig().base_url
        url = base + "faq/"
        self.assertEqual(normalize_url(url + "?x=1", base), url)
        self.assertIsNone(normalize_url("https://www.ikea.com/gb/en/customer-service/", base))
        rows = [{"document_id": "IKEA-US-002", "url": url}]
        result = merge_sources(rows, [{"url": url + "?x=1"}, {"url": base + "support/"}], base)
        self.assertEqual([r["document_id"] for r in result], ["IKEA-US-002", "IKEA-US-003"])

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
