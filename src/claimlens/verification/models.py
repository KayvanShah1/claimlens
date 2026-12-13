from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Verdict(StrEnum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNSUPPORTED = "UNSUPPORTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class ExtractedClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    source_text: str
    ambiguous: bool


class ExtractionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claims: list[ExtractedClaim]


class Claim(ExtractedClaim):
    claim_num: int = Field(ge=1)


class ClaimExtractionResult(BaseModel):
    question: str | None
    ai_answer: str | None = None
    claims: list[Claim]
    mode: Literal["groq", "sentence", "reviewed"]


class Evidence(BaseModel):
    chunk_id: str
    text: str
    source_url: str | None = None


class ScoredEvidence(Evidence):
    entailment: float
    contradiction: float
    neutral: float


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_num: int
    verdict: Verdict
    reason: str
    evidence: str | None


class JudgeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdicts: list[JudgeVerdict]


class ClaimVerdict(BaseModel):
    claim: Claim
    verdict: Verdict
    reason: str
    evidence: list[ScoredEvidence | Evidence] = Field(default_factory=list)
    candidate_chunk_ids: list[str] = Field(default_factory=list)


class GroundednessResult(BaseModel):
    question: str | None
    ai_answer: str | None = None
    extraction_mode: Literal["groq", "sentence", "reviewed"]
    claims: list[ClaimVerdict]
    groundedness: float | None
    counts: dict[Verdict, int]
    fully_grounded: bool | None
    timings_ms: dict[str, float] = Field(default_factory=dict)
