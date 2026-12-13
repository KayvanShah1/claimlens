from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal["SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "NEEDS_REVIEW"]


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


class ClaimVerdict(BaseModel):
    claim: Claim
    verdict: Verdict
    reason: str
    evidence: list[ScoredEvidence] = Field(default_factory=list)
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
