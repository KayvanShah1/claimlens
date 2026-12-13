from time import perf_counter
from typing import Protocol

from cl_utils import get_logger
from claimlens.llm.client import GroqClient
from claimlens.settings import CheckerSettings
from claimlens.verification.claims import extract_claims
from claimlens.verification.evidence import EvidenceSource, IndexedReference, focused_sentences, raw_reference
from claimlens.verification.models import (
    Claim,
    ClaimExtractionResult,
    ClaimVerdict,
    Evidence,
    GroundednessResult,
    ScoredEvidence,
    Verdict,
)
from claimlens.verification.verdicts import aggregate, summarize, verify_with_groq

logger = get_logger(__name__)


class EvidenceScorer(Protocol):
    def score(self, claim: str, candidates: list[Evidence]) -> list[ScoredEvidence]: ...


class Checker:
    def __init__(
        self,
        settings: CheckerSettings | None = None,
        *,
        client: GroqClient | None = None,
        nli: EvidenceScorer | None = None,
    ):
        self.settings = settings or CheckerSettings()
        mode = self.settings.extraction_mode
        self.client = client
        if mode == "sentence":
            self.client = None
        elif self.client is None and (mode == "groq" or self.settings.groq.api_keys):
            self.client = GroqClient(self.settings.groq)
        self.nli = nli
        self.verify_with_groq = self.client is not None and nli is None
        self.indexed_reference = IndexedReference(self.settings)

    def extract(self, answer: str, question: str | None = None) -> ClaimExtractionResult:
        try:
            return extract_claims(answer, question, client=self.client)
        except RuntimeError:
            if self.settings.extraction_mode != "auto" or self.client is None:
                raise
            logger.warning("Groq unavailable, using sentence extraction and local verification")
            return extract_claims(answer, question)

    def _verify_local(self, claim: Claim, candidates: list[Evidence]) -> ClaimVerdict:
        if not candidates:
            return aggregate(claim, [], candidates, self.settings.nli)
        if self.nli is None:
            from claimlens.verification.nli import NLIModel

            self.nli = NLIModel(self.settings)
        # A single candidate can contain several policy statements, including a raw reference.
        passages = focused_sentences(claim.text, candidates)
        scores = self.nli.score(claim.text, passages)
        return aggregate(claim, scores, candidates, self.settings.nli)

    def verify(self, extraction: ClaimExtractionResult, retrieve_evidence: EvidenceSource) -> GroundednessResult:
        started = perf_counter()
        results = []
        use_groq = self.verify_with_groq and extraction.mode != "sentence"
        timings = {"retrieval": 0.0}
        for claim in extraction.claims:
            stage = perf_counter()
            candidates = [] if claim.ambiguous else retrieve_evidence(claim.text)
            timings["retrieval"] += (perf_counter() - stage) * 1000
            stage = perf_counter()
            if use_groq and candidates:
                try:
                    results.append(verify_with_groq(self.client, claim, candidates))
                    continue
                except ValueError as error:
                    # Reject invalid model output without losing the verdicts for other claims.
                    results.append(
                        ClaimVerdict(
                            claim=claim,
                            verdict=Verdict.NEEDS_REVIEW,
                            reason=str(error),
                            candidate_chunk_ids=[item.chunk_id for item in candidates],
                        )
                    )
                    continue
                except RuntimeError:
                    if self.settings.extraction_mode != "auto":
                        raise
                    logger.warning("Groq unavailable, using local verification for the rest of this answer")
                    use_groq = False
                finally:
                    timings["groq"] = timings.get("groq", 0) + (perf_counter() - stage) * 1000
            stage = perf_counter()
            results.append(self._verify_local(claim, candidates))
            timings["nli"] = timings.get("nli", 0) + (perf_counter() - stage) * 1000

        report = summarize(extraction, results)
        report.timings_ms = {**timings, "verification": (perf_counter() - started) * 1000}
        return report

    def _check(self, source: EvidenceSource, answer: str, question: str | None) -> GroundednessResult:
        started = perf_counter()
        extraction = self.extract(answer, question)
        extraction_ms = (perf_counter() - started) * 1000
        result = self.verify(extraction, source)
        result.timings_ms["extraction"] = extraction_ms
        return result

    def check(self, reference: str, answer: str, *, question: str | None = None) -> GroundednessResult:
        return self._check(raw_reference(reference), answer, question)

    def check_document(self, document_id: str, answer: str, *, question: str | None = None) -> GroundednessResult:
        return self._check(self.indexed_reference.for_document(document_id), answer, question)

    def close(self) -> None:
        if self.client is not None:
            self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def check_groundedness(
    reference: str, answer: str, *, question: str | None = None, settings: CheckerSettings | None = None
) -> GroundednessResult:
    with Checker(settings) as checker:
        return checker.check(reference, answer, question=question)
