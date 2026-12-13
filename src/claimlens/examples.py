from pathlib import Path

from cl_utils.settings import PROJECT_ROOT
from pydantic import BaseModel, TypeAdapter, model_validator

from claimlens.verification.models import Verdict

DEFAULT_CASES_PATH = PROJECT_ROOT / "evals" / "datasets" / "cases.json"
IKEA_CASES_PATH = DEFAULT_CASES_PATH.with_name("ikea_cases.json")


class GoldClaim(BaseModel):
    text: str
    source_text: str
    verdict: Verdict
    evidence: str | None = None


class Example(BaseModel):
    name: str
    reference: str | None = None
    document_id: str | None = None
    document_sha256: str | None = None
    answer: str
    question: str | None = None
    claims: list[GoldClaim]

    @model_validator(mode="after")
    def validate_reference(self):
        if (self.reference is None) == (self.document_id is None):
            raise ValueError("Provide either reference text or document_id, exclusively")
        if not (self.reference or self.document_id).strip():
            raise ValueError("Reference text or document_id must not be empty")
        if self.document_sha256 is not None and self.document_id is None:
            raise ValueError("document_sha256 requires document_id")
        return self


def load_examples(path: Path = DEFAULT_CASES_PATH) -> list[Example]:
    return TypeAdapter(list[Example]).validate_json(path.read_bytes())
