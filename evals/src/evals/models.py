from pydantic import BaseModel

from claimlens.examples import Example
from claimlens.verification.models import GroundednessResult, JudgeVerdict, Verdict


class CaseResult(BaseModel):
    example: Example
    reviewed_claim_results: GroundednessResult
    end_to_end: GroundednessResult
    judge: list[JudgeVerdict] | None = None
    extraction_judge: dict | None = None

    @property
    def gold_groundedness(self) -> float:
        return sum(claim.verdict == Verdict.SUPPORTED for claim in self.example.claims) / len(self.example.claims)
