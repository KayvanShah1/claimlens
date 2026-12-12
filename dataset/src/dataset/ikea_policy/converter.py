"""Convert local HTML snapshots to Markdown without rewriting the text."""
import argparse
import re
from pathlib import Path
from zipfile import ZipFile

from markdownify import markdownify

from .boilerplate import policy_body
from .config import DatasetConfig


def convert_html(html: bytes | str) -> str:
    text = markdownify(str(policy_body(html)), heading_style="ATX", strip=["img"])
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def html_entries(archive: Path | None, raw_dir: Path):
    if archive:
        with ZipFile(archive) as zf:
            for name in zf.namelist():
                if name.endswith(".html"):
                    yield Path(name).stem, zf.read(name)
    else:
        for path in sorted(raw_dir.glob("*.html")):
            yield path.stem, path.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Existing rendered HTML ZIP")
    parser.add_argument("--id", help="Convert one document")
    args = parser.parse_args()
    config = DatasetConfig()
    count = 0
    for doc_id, html in html_entries(args.archive, config.raw_dir):
        if args.id and args.id != doc_id:
            continue
        (config.markdown_dir / f"{doc_id}.md").write_text(convert_html(html), encoding="utf-8")
        count += 1
    print(f"Converted {count} documents: {config.markdown_dir}")


if __name__ == "__main__":
    main()
