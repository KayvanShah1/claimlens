"""Select the policy body and remove structural website chrome, not policy text."""
from bs4 import BeautifulSoup, Tag


def policy_body(html: bytes | str) -> Tag:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("main, [role=main]")
    if main is None:
        raise ValueError("Missing main content")
    # Knowledge articles have a dedicated document body; related articles are siblings.
    body = main.select_one(".document") or main
    for element in body.select(
        "script, style, noscript, svg, nav, footer, "
        "[role=navigation], [role=contentinfo], .ap-container, "
        "#onetrust-banner-sdk, #onetrust-pc-sdk"
    ):
        if element.parent is not None:
            element.decompose()
    # Preserve FAQ controls as headings and keep their answer panels (even if hidden).
    for button in body.select("button[aria-expanded]"):
        if button.parent is None:
            continue
        if button.find_parent(["h1", "h2", "h3", "h4", "h5", "h6"]):
            button.unwrap()
        else:
            heading = soup.new_tag("h3")
            for child in list(button.contents):
                heading.append(child.extract())
            button.replace_with(heading)
    for element in body.select("a"):
        if element.get_text(" ", strip=True).lower() == "skip to main content":
            element.decompose()
    if not body.select_one("h1") or not body.get_text(" ", strip=True):
        raise ValueError("Missing policy title or text")
    return body
