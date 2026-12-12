"""Dataset paths relative to the ClaimLens workspace."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DATA_DIR = PROJECT_ROOT / "data" / "ikea_policy"
SOURCES = DATA_DIR / "sources.json"
RAW_DIR = DATA_DIR / "raw"
MARKDOWN_DIR = DATA_DIR / "markdown"


def initialize() -> None:
    for path in (RAW_DIR, MARKDOWN_DIR):
        path.mkdir(parents=True, exist_ok=True)
