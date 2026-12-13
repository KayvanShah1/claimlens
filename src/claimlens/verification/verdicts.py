"""Pure verdict and groundedness policies; no model or database dependencies."""

from claimlens.settings import NLIConfig
from claimlens.verification.models import Claim, ClaimExtractionResult, ClaimVerdict, Evidence, GroundednessResult, ScoredEvidence, Verdict

VERDICTS = ("SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "NEEDS_REVIEW")


def aggregate(
    claim: Claim, scores: list[ScoredEvidence], candidates: list[Evidence], config: NLIConfig
) -> ClaimVerdict:
    best_support = max(scores, key=lambda item: item.entailment, default=None)
    best_conflict = max(scores, key=lambda item: item.contradiction, default=None)
    supported = best_support is not None and best_support.entailment >= config.entailment_threshold
    contradicted = best_conflict is not None and best_conflict.contradiction >= config.contradiction_threshold
    verdict: Verdict
    evidence = []
    if claim.ambiguous:
        verdict, reason = "NEEDS_REVIEW", "The claim contains unresolved context."
    elif supported and contradicted:
        verdict, reason = "NEEDS_REVIEW", "Evidence appears to both support and contradict the claim."
        evidence = [best_support, best_conflict]
    elif supported:
        verdict, reason = "SUPPORTED", "Retrieved evidence entails the claim."
        evidence = [best_support]
    elif contradicted:
        verdict, reason = "CONTRADICTED", "Retrieved evidence contradicts the claim."
        evidence = [best_conflict]
    else:
        verdict, reason = "UNSUPPORTED", "No sufficiently supporting or contradicting evidence was found."
        if best_support is not None:
            evidence = [best_support]
    return ClaimVerdict(
        claim=claim,
        verdict=verdict,
        reason=reason,
        evidence=evidence,
        candidate_chunk_ids=[candidate.chunk_id for candidate in candidates],
    )


def summarize(extraction: ClaimExtractionResult, results: list[ClaimVerdict]) -> GroundednessResult:
    counts = {verdict: sum(item.verdict == verdict for item in results) for verdict in VERDICTS}
    groundedness = counts["SUPPORTED"] / len(results) if results else None
    return GroundednessResult(
        question=extraction.question,
        extraction_mode=extraction.mode,
        claims=results,
        counts=counts,
        groundedness=groundedness,
        fully_grounded=groundedness == 1 if groundedness is not None else None,
    )
