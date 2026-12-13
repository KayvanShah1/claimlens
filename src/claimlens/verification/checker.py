from collections.abc import Callable
from time import perf_counter

from claimlens.llm.client import GroqClient
from claimlens.settings import CheckerSettings, NLIConfig
from claimlens.verification.claims import extract_claims
from claimlens.verification.models import (
    Claim,
    ClaimExtractionResult,
    ClaimVerdict,
    Evidence,
    GroundednessResult,
    ScoredEvidence,
    Verdict,
)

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


class Checker:
    def __init__(self, settings: CheckerSettings | None = None, *, client=None, nli=None):
        self.settings = settings or CheckerSettings()
        self.client = client
        self.nli = nli
        self.embedding = None

    def extract(self, answer: str, question: str | None = None):
        mode = self.settings.extraction_mode
        if mode != "sentence" and (self.client is not None or mode == "groq" or self.settings.groq.api_keys):
            if self.client is None:
                self.client = GroqClient(self.settings.groq)
            return extract_claims(answer, question, client=self.client)
        return extract_claims(answer, question)

    def verify(
        self, extraction: ClaimExtractionResult, retrieve_evidence: Callable[[str], list[Evidence]]
    ) -> GroundednessResult:
        started = perf_counter()
        results = []
        retrieval_ms = 0.0
        nli_ms = 0.0
        for claim in extraction.claims:
            stage = perf_counter()
            candidates = retrieve_evidence(claim.text)
            retrieval_ms += (perf_counter() - stage) * 1000
            stage = perf_counter()
            if candidates and not claim.ambiguous:
                if self.nli is None:
                    from claimlens.verification.nli import NLIModel

                    self.nli = NLIModel(self.settings)
                scores = self.nli.score(claim.text, candidates)
            else:
                scores = []
            nli_ms += (perf_counter() - stage) * 1000
            results.append(aggregate(claim, scores, candidates, self.settings.nli))
        counts = {verdict: sum(item.verdict == verdict for item in results) for verdict in VERDICTS}
        groundedness = counts["SUPPORTED"] / len(results) if results else None
        return GroundednessResult(
            question=extraction.question,
            extraction_mode=extraction.mode,
            claims=results,
            counts=counts,
            groundedness=groundedness,
            fully_grounded=groundedness == 1 if groundedness is not None else None,
            timings_ms={
                "retrieval": retrieval_ms,
                "nli": nli_ms,
                "verification": (perf_counter() - started) * 1000,
            },
        )

    def check(
        self, reference: str, answer: str, *, question: str | None = None
    ) -> GroundednessResult:
        if not reference.strip():
            raise ValueError("Reference must not be empty")
        started = perf_counter()
        extraction = self.extract(answer, question)
        extraction_ms = (perf_counter() - started) * 1000
        # Examine every token window of a supplied reference, without needing a corpus or embedding model.
        result = self.verify(extraction, lambda _: [Evidence(chunk_id="reference", text=reference)])
        result.timings_ms["extraction"] = extraction_ms
        return result

    def check_document(
        self, document_id: str, answer: str, *, question: str | None = None
    ) -> GroundednessResult:
        from claimlens.reference.embeddings import embedding_model
        from claimlens.retrieval import retrieve

        started = perf_counter()
        extraction = self.extract(answer, question)
        extraction_ms = (perf_counter() - started) * 1000

        def search(claim):
            if self.embedding is None:
                self.embedding = embedding_model(self.settings)
            rows = retrieve(self.settings, claim, document_id, self.embedding)
            return [
                Evidence(chunk_id=row["chunk_id"], text=row["search_text"], source_url=row["source_url"])
                for row in rows
            ]

        result = self.verify(extraction, search)
        result.timings_ms["extraction"] = extraction_ms
        return result

    def close(self):
        if self.client is not None:
            self.client.close()


def check_groundedness(
    reference: str, answer: str, *, question: str | None = None, settings: CheckerSettings | None = None
) -> GroundednessResult:
    checker = Checker(settings)
    try:
        return checker.check(reference, answer, question=question)
    finally:
        checker.close()
