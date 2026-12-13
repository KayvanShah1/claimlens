import pytest

from claimlens.settings import CheckerSettings, NLIConfig
from claimlens.verification.checker import Checker
from claimlens.verification.claims import extract_claims
from claimlens.verification.models import Claim, ExtractedClaim, ExtractionOutput, ScoredEvidence, Verdict
from claimlens.verification.verdicts import aggregate


def test_conflicting_evidence():
    claim = Claim(claim_num=1, text="Returns are free.", source_text="Returns are free.", ambiguous=False)
    support = ScoredEvidence(chunk_id="1", text="Free returns.", entailment=0.95, contradiction=0.01, neutral=0.04)
    conflict = ScoredEvidence(chunk_id="2", text="Returns cost $10.", entailment=0.01, contradiction=0.95, neutral=0.04)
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
