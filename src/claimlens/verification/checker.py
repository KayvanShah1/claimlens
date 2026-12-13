"""Operational facade: extract claims, select evidence, verify and summarize."""

from time import perf_counter
from typing import Protocol

from claimlens.llm.client import GroqClient
from claimlens.settings import CheckerSettings
from claimlens.verification.claims import extract_claims
from claimlens.verification.evidence import EvidenceSource, IndexedReference, raw_reference
from claimlens.verification.models import ClaimExtractionResult, Evidence, GroundednessResult, ScoredEvidence
from claimlens.verification.verdicts import aggregate, summarize


class EvidenceScorer(Protocol):
    def score(self, claim: str, candidates: list[Evidence]) -> list[ScoredEvidence]: ...


class Checker:
    def __init__(
        self, settings: CheckerSettings | None = None, *, client: GroqClient | None = None,
        nli: EvidenceScorer | None = None,
    ):
        self.settings = settings or CheckerSettings()
        self.client = client
        self.nli = nli
        self.indexed_reference = IndexedReference(self.settings)

    def extract(self, answer: str, question: str | None = None) -> ClaimExtractionResult:
        mode = self.settings.extraction_mode
        if mode == "sentence":
            return extract_claims(answer, question)
        if self.client is None and (mode == "groq" or self.settings.groq.api_keys):
            self.client = GroqClient(self.settings.groq)
        return extract_claims(answer, question, client=self.client)

    def _score(self, claim: str, candidates: list[Evidence]) -> list[ScoredEvidence]:
        if not candidates:
            return []
        if self.nli is None:
            from claimlens.verification.nli import NLIModel

            self.nli = NLIModel(self.settings)
        return self.nli.score(claim, candidates)

    def verify(self, extraction: ClaimExtractionResult, retrieve_evidence: EvidenceSource) -> GroundednessResult:
        started = perf_counter()
        results = []
        retrieval_ms = nli_ms = 0.0
        for claim in extraction.claims:
            stage = perf_counter()
            candidates = [] if claim.ambiguous else retrieve_evidence(claim.text)
            retrieval_ms += (perf_counter() - stage) * 1000
            stage = perf_counter()
            scores = self._score(claim.text, candidates)
            nli_ms += (perf_counter() - stage) * 1000
            results.append(aggregate(claim, scores, candidates, self.settings.nli))

        report = summarize(extraction, results)
        report.timings_ms = {
            "retrieval": retrieval_ms,
            "nli": nli_ms,
            "verification": (perf_counter() - started) * 1000,
        }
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
