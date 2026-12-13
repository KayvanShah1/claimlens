"""Read the shared handwritten fictional examples; no evaluation dependency."""

from pathlib import Path

from cl_utils.settings import PROJECT_ROOT
from pydantic import BaseModel, TypeAdapter

from claimlens.verification.models import Verdict

DEFAULT_CASES_PATH = PROJECT_ROOT / "evals" / "datasets" / "cases.json"


class GoldClaim(BaseModel):
    text: str
    source_text: str
    verdict: Verdict
    evidence: str | None = None


class Example(BaseModel):
    name: str
    reference: str
    answer: str
    question: str | None = None
    claims: list[GoldClaim]


def load_examples(path: Path = DEFAULT_CASES_PATH) -> list[Example]:
    return TypeAdapter(list[Example]).validate_json(path.read_bytes())
