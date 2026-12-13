import json
import re

from claimlens.settings import NLIConfig
from claimlens.verification.models import (
    Claim,
    ClaimExtractionResult,
    ClaimVerdict,
    Evidence,
    GroundednessResult,
    JudgeOutput,
    JudgeVerdict,
    ScoredEvidence,
    Verdict,
)
from claimlens.verification.prompts import JUDGE_PROMPT


def judge_claims(model, reference: str, claims: list[Claim]) -> list[JudgeVerdict]:
    assertions = [claim.model_dump(exclude={"source_text"}) for claim in claims]
    result = model.generate(
        JUDGE_PROMPT + json.dumps({"reference": reference, "claims": assertions}),
        schema=JudgeOutput,
    )
    by_id = {item.claim_num: item for item in result.verdicts}
    if len(by_id) != len(result.verdicts) or set(by_id) != {claim.claim_num for claim in claims}:
        raise ValueError("Judge must return exactly one verdict per claim")
    for item in result.verdicts:
        if item.evidence is not None:
            quote = item.evidence
            if quote not in reference and quote.startswith('"') and quote.endswith('"'):
                item.evidence = quote[1:-1]
            if not item.evidence.strip():
                raise ValueError("Judge evidence must be a verbatim reference excerpt")
            if item.evidence not in reference:
                # Recover the exact source span when the model rendered Markdown bold or normalized spaces.
                tokens = re.findall(r"\w+|\s+|[^\w\s]", item.evidence)
                pattern = r"(?:\*\*)?".join(r"\s+" if token.isspace() else re.escape(token) for token in tokens)
                matches = list(re.finditer(pattern, reference))
                if len(matches) != 1:
                    raise ValueError("Judge evidence must be a verbatim reference excerpt")
                item.evidence = matches[0].group()
        if item.verdict in {Verdict.SUPPORTED, Verdict.CONTRADICTED} and not item.evidence:
            raise ValueError("Judge must cite supporting or contradicting evidence")
    return [by_id[claim.claim_num] for claim in claims]


def verify_with_groq(client, claim: Claim, candidates: list[Evidence]) -> ClaimVerdict:
    reference = "\n\n".join(candidate.text for candidate in candidates)
    result = judge_claims(client, reference, [claim])[0]
    evidence = []
    if result.evidence:
        source = next((item for item in candidates if result.evidence in item.text), None)
        if source is None:
            raise ValueError("Evidence must come from a single passage")
        evidence.append(source.model_copy(update={"text": result.evidence}))
    return ClaimVerdict(
        claim=claim,
        verdict=result.verdict,
        reason=result.reason,
        evidence=evidence,
        candidate_chunk_ids=[candidate.chunk_id for candidate in candidates],
    )


def aggregate(
    claim: Claim, scores: list[ScoredEvidence], candidates: list[Evidence], config: NLIConfig
) -> ClaimVerdict:
    best_support = max(scores, key=lambda item: item.entailment, default=None)
    best_conflict = max(scores, key=lambda item: item.contradiction, default=None)
    supported = best_support is not None and best_support.entailment >= config.entailment_threshold
    contradicted = best_conflict is not None and best_conflict.contradiction >= config.contradiction_threshold
    evidence = []
    if claim.ambiguous:
        verdict, reason = Verdict.NEEDS_REVIEW, "The claim contains unresolved context."
    elif supported and contradicted:
        verdict, reason = Verdict.NEEDS_REVIEW, "Evidence appears to both support and contradict the claim."
        evidence = [best_support, best_conflict]
    elif supported:
        verdict, reason = Verdict.SUPPORTED, "Retrieved evidence entails the claim."
        evidence = [best_support]
    elif contradicted:
        verdict, reason = Verdict.CONTRADICTED, "Retrieved evidence contradicts the claim."
        evidence = [best_conflict]
    else:
        verdict, reason = Verdict.UNSUPPORTED, "No sufficiently supporting or contradicting evidence was found."
    return ClaimVerdict(
        claim=claim,
        verdict=verdict,
        reason=reason,
        evidence=evidence,
        candidate_chunk_ids=[candidate.chunk_id for candidate in candidates],
    )


def summarize(extraction: ClaimExtractionResult, results: list[ClaimVerdict]) -> GroundednessResult:
    counts = {verdict: sum(item.verdict == verdict for item in results) for verdict in Verdict}
    groundedness = counts[Verdict.SUPPORTED] / len(results) if results else None
    return GroundednessResult(
        question=extraction.question,
        ai_answer=extraction.ai_answer,
        extraction_mode=extraction.mode,
        claims=results,
        counts=counts,
        groundedness=groundedness,
        fully_grounded=groundedness == 1 if groundedness is not None else None,
    )
