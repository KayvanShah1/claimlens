import pytest

from claimlens.examples import load_examples
from claimlens.settings import CheckerSettings, NLIConfig
from claimlens.verification.checker import Checker
from claimlens.verification.claims import extract_claims
from claimlens.verification.models import Claim, ExtractedClaim, ExtractionOutput, ScoredEvidence
from claimlens.verification.verdicts import aggregate


class FakeNLI:
    """Deterministic fixture for orchestration tests; not a model-accuracy test."""

    def score(self, claim, candidates):
        scores = {
            "Returns are accepted within 30 days.": (0.95, 0.02, 0.03),
            "Return shipping is free.": (0.01, 0.97, 0.02),
            "Unopened lamps can be returned within 30 days with a receipt.": (0.95, 0.02, 0.03),
        }
        entailment, contradiction, neutral = scores.get(claim, (0.05, 0.05, 0.90))
        return [
            ScoredEvidence(**item.model_dump(), entailment=entailment, contradiction=contradiction, neutral=neutral)
            for item in candidates
        ]


@pytest.mark.parametrize("example", load_examples()[:3], ids=lambda item: item.name)
def test_required_examples(tmp_path, example):
    settings = CheckerSettings(project_root=tmp_path, extraction_mode="sentence")
    checker = Checker(settings, nli=FakeNLI())
    result = checker.check(example.reference, example.answer)
    assert [item.verdict for item in result.claims] == [item.verdict for item in example.claims]
    assert result.groundedness == sum(item.verdict == "SUPPORTED" for item in example.claims) / len(example.claims)


def test_context_aware_extraction():
    class FakeClient:
        def generate(self, prompt, schema):
            assert "customized sofa" in prompt
            assert "Yes, within 30 days." in prompt
            assert schema is ExtractionOutput
            return ExtractionOutput(
                claims=[
                    ExtractedClaim(
                        text="A customized sofa can be returned within 30 days.",
                        source_text="Yes, within 30 days.",
                        ambiguous=False,
                    )
                ]
            )

    result = extract_claims("Yes, within 30 days.", "Can I return my customized sofa?", client=FakeClient())
    assert result.claims[0].claim_num == 1
    assert result.claims[0].text.startswith("A customized sofa")
    assert result.mode == "groq"


def test_conflicting_evidence():
    claim = Claim(claim_num=1, text="Returns are free.", source_text="Returns are free.", ambiguous=False)
    support = ScoredEvidence(chunk_id="1", text="Free returns.", entailment=0.95, contradiction=0.01, neutral=0.04)
    conflict = ScoredEvidence(chunk_id="2", text="Returns cost $10.", entailment=0.01, contradiction=0.95, neutral=0.04)
    assert aggregate(claim, [support, conflict], [support, conflict], NLIConfig()).verdict == "NEEDS_REVIEW"


def test_empty_claims(tmp_path):
    from claimlens.verification.models import ClaimExtractionResult

    checker = Checker(CheckerSettings(project_root=tmp_path))
    result = checker.verify(ClaimExtractionResult(question=None, claims=[], mode="groq"), lambda _: [])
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
    assert aggregate(claim, [], [], NLIConfig()).verdict == "NEEDS_REVIEW"
