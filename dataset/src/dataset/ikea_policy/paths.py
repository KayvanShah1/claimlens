"""All acquired content and generated reports stay in the ignored data directory."""
import os
from pathlib import Path


def repository_root() -> Path:
    for candidate in (Path(__file__).resolve(), Path.cwd().resolve()):
        for parent in (candidate, *candidate.parents):
            if (parent / "pyproject.toml").is_file() and (parent / "dataset").is_dir():
                return parent
    raise RuntimeError("Run from the ClaimLens workspace or set CLAIMLENS_DATA_DIR")


DATA_DIR = Path(os.environ["CLAIMLENS_DATA_DIR"]).expanduser().resolve() if "CLAIMLENS_DATA_DIR" in os.environ else repository_root() / "data"
ROOT = DATA_DIR / "ikea_policy"
SOURCES = ROOT / "sources.json"
RAW = ROOT / "raw"
RENDERED = ROOT / "rendered"
MARKDOWN = ROOT / "markdown"
REPORTS = ROOT / "reports"


def initialize() -> None:
    for path in (ROOT, RAW, RENDERED, MARKDOWN, REPORTS):
        path.mkdir(parents=True, exist_ok=True)
