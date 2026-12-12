"""Dataset scope and acquisition defaults."""
from urllib.parse import urlsplit, urlunsplit

BASE_URL = "https://www.ikea.com/us/en/customer-service/"
MAP_QUERIES = ("", "faq", "knowledge/articles", "returns-claims", "services", "terms-conditions")
MAP_LIMIT = 300
REQUEST_DELAY = 1.5
TIMEOUT = (10, 45)
USER_AGENT = "ClaimLensPolicyCorpus/1.0 (authorized document collection)"


def normalize_url(url: str) -> str:
    """Canonicalize only URLs within the approved US customer-service scope."""
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    root = urlsplit(BASE_URL).path.rstrip("/")
    if (parts.scheme != "https" or parts.netloc != "www.ikea.com"
            or not (path == root or path.startswith(root + "/"))):
        raise ValueError(f"Out-of-scope URL: {url}")
    if not path.endswith(".html"):
        path += "/"
    return urlunsplit(("https", "www.ikea.com", path, "", ""))
