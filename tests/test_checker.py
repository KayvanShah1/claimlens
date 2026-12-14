import pytest

from claimlens.settings import CheckerSettings, NLIConfig
from claimlens.verification.checker import Checker
from claimlens.verification.claims import extract_claims
from claimlens.verification.evidence import focused_sentences
from claimlens.verification.models import Claim, ExtractedClaim, ExtractionOutput, ScoredEvidence, Verdict
from claimlens.verification.verdicts import aggregate


def test_conflicting_evidence():
    claim = Claim(claim_num=1, text="Returns are free.", source_text="Returns are free.", ambiguous=False)
    support = ScoredEvidence(chunk_id="1", text="Free returns.", entailment=0.95, contradiction=0.01, neutral=0.04)
    conflict = ScoredEvidence(chunk_id="2", text="Returns cost $10.", entailment=0.01, contradiction=0.95, neutral=0.04)
    exact = support.model_copy(update={"text": claim.text})
    assert focused_sentences(claim.text, [exact, conflict]) == [exact, conflict]
    assert aggregate(claim, [support, conflict], [support, conflict], NLIConfig()).verdict == Verdict.NEEDS_REVIEW


def test_empty_claims(tmp_path):
    from claimlens.verification.models import ClaimExtractionResult

    checker = Checker(CheckerSettings(project_root=tmp_path))
    result = checker.verify(ClaimExtractionResult(question=None, claims=[], mode="groq"), lambda _: [])
    assert result.counts == dict.fromkeys(Verdict, 0)
    assert result.groundedness is None
    assert result.fully_grounded is None


def test_reject_non_verbatim_source():
    class FakeClient:
        def generate(self, prompt, schema):
            return ExtractionOutput(
                claims=[ExtractedClaim(text="Returns are free.", source_text="Invented quote", ambiguous=False)]
            )

    with pytest.raises(ValueError, match="non-verbatim"):
        extract_claims("Returns are free.", client=FakeClient())


def test_ambiguous_claim_requires_review():
    claim = Claim(claim_num=1, text="It is free.", source_text="It is free.", ambiguous=True)
    assert aggregate(claim, [], [], NLIConfig()).verdict == Verdict.NEEDS_REVIEW


def test_local_raw_reference_selects_sentences(tmp_path):
    class RecordingScorer:
        def __init__(self):
            self.calls = []

        def score(self, claim, candidates):
            self.calls.append((claim, candidates))
            return [
                ScoredEvidence(**item.model_dump(), entailment=0.95, contradiction=0.01, neutral=0.04)
                for item in candidates
            ]

    reference = (
        "Unopened products can be returned within 30 days with a valid receipt.\n"
        "Customized products cannot be returned.\n"
        "Return shipping costs $10 per order.\n"
        "Damaged products qualify for free return shipping.\n"
        "Refunds are issued to the original payment method."
    )
    claim = "Damaged products qualify for free return shipping."
    scorer = RecordingScorer()
    checker = Checker(CheckerSettings(project_root=tmp_path, extraction_mode="sentence"), nli=scorer)
    result = checker.check(reference, claim)
    ((scored_claim, passages),) = scorer.calls
    assert scored_claim == claim
    assert [item.text for item in passages] == [claim]
    assert all(item.text in reference and item.text != reference for item in passages)
    assert all(item.chunk_id == "reference" for item in passages)
    assert result.claims[0].verdict == Verdict.SUPPORTED
    assert result.claims[0].candidate_chunk_ids == ["reference"]
