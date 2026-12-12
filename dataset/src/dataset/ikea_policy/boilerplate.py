"""Remove website chrome while retaining policy and FAQ content."""

from bs4 import BeautifulSoup, Tag

CHROME_SELECTOR = (
    "script, style, noscript, svg, nav, footer, [role=navigation], "
    "[role=contentinfo], .ap-container, #onetrust-banner-sdk, #onetrust-pc-sdk"
)


def policy_body(html: bytes | str) -> Tag:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("main, [role=main]")
    if main is None:
        raise ValueError("Missing main content")
    body = main.select_one(".document") or main
    for node in body.select(CHROME_SELECTOR):
        if node.parent is not None:
            node.decompose()

    # Preserve the question and its answer, including collapsed FAQ panels.
    for button in body.select("button[aria-expanded]"):
        if button.find_parent(["h1", "h2", "h3", "h4", "h5", "h6"]):
            button.unwrap()
        else:
            heading = soup.new_tag("h3")
            for child in list(button.contents):
                heading.append(child.extract())
            button.replace_with(heading)
    for link in body.select("a"):
        if link.get_text(" ", strip=True).lower() == "skip to main content":
            link.decompose()
    # Markdownify trims line breaks at the end of emphasis, joining adjacent clauses.
    for emphasis in body.select("strong, b, em, i"):
        while emphasis.contents and getattr(emphasis.contents[-1], "name", None) == "br":
            emphasis.insert_after(emphasis.contents[-1].extract())
        if not emphasis.get_text(strip=True):
            emphasis.unwrap()
    for caption in body.select(".action-list-item__caption"):
        if caption.get_text(strip=True):
            caption.insert_before(": ")
    return body
