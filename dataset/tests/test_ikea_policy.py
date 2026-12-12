import unittest

from dataset.ikea_policy.config import normalize_url
from dataset.ikea_policy.converter import convert_html
from dataset.ikea_policy.crawler import merge_sources


class DatasetTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(normalize_url("https://www.ikea.com/us/en/customer-service/faq?x=1"),
                         "https://www.ikea.com/us/en/customer-service/faq/")
        with self.assertRaises(ValueError):
            normalize_url("https://www.ikea.com/gb/en/customer-service/")

    def test_manifest_preserves_ids(self):
        url = "https://www.ikea.com/us/en/customer-service/faq/"
        rows = [{"document_id": "IKEA-US-002", "url": url, "title": "FAQ"}]
        result = merge_sources(rows, [{"url": url + "?x=1"},
                                      {"url": "https://www.ikea.com/us/en/customer-service/support/"}])
        self.assertEqual([r["document_id"] for r in result], ["IKEA-US-002", "IKEA-US-003"])

    def test_faq_and_nested_list(self):
        html = """<html><header>Menu</header><main><h1>Policy</h1>
        <button aria-expanded="false">Can I return it?</button>
        <div hidden><p>Within 30 days.</p><ul><li>Receipt<ul><li>Original</li></ul></li></ul></div>
        <script>junk()</script><nav>Navigation</nav></main><footer>Footer</footer></html>"""
        text = convert_html(html)
        for value in ("# Policy", "### Can I return it?", "Within 30 days.", "Original"):
            self.assertIn(value, text)
        for value in ("Menu", "Navigation", "junk()", "Footer"):
            self.assertNotIn(value, text)


if __name__ == "__main__":
    unittest.main()
