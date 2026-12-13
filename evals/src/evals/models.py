from pydantic import BaseModel, ConfigDict

from claimlens.examples import Example
from claimlens.verification.models import GroundednessResult, Verdict


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_num: int
    verdict: Verdict
    reason: str
    evidence: str | None


class JudgeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdicts: list[JudgeVerdict]


class CaseResult(BaseModel):
    example: Example
    reviewed_claim_results: GroundednessResult
    end_to_end: GroundednessResult
    judge: list[JudgeVerdict] | None = None
    extraction_judge: dict | None = None

    @property
    def gold_groundedness(self) -> float:
        return sum(claim.verdict == "SUPPORTED" for claim in self.example.claims) / len(self.example.claims)
