from io import StringIO

from rich.console import Console

from claimlens.cli import print_result
from claimlens.verification.models import Claim, ClaimExtractionResult, ClaimVerdict, Evidence, Verdict
from claimlens.verification.verdicts import summarize


def test_mixed_report():
    claims = [
        Claim(claim_num=i, text=text, source_text=text, ambiguous=False)
        for i, text in enumerate(("Returns within 30 days.", "Free shipping.", "48-hour refunds."), 1)
    ]
    verdicts = [
        ClaimVerdict(
            claim=claims[0],
            verdict=Verdict.SUPPORTED,
            reason="Supported",
            evidence=[Evidence(chunk_id="reference", text="Returns within 30 days.")],
        ),
        ClaimVerdict(claim=claims[1], verdict=Verdict.CONTRADICTED, reason="Shipping costs $10."),
        ClaimVerdict(claim=claims[2], verdict=Verdict.UNSUPPORTED, reason="No evidence"),
    ]
    result = summarize(ClaimExtractionResult(question=None, claims=claims, mode="sentence"), verdicts)
    stream = StringIO()
    print_result(result, Console(file=stream, width=160, color_system=None))
    output = stream.getvalue()
    assert "33.33% (1/3 supported)" in output
    assert "Source: reference" in output
    assert "CONTRADICTED" in output
    assert "UNSUPPORTED" in output


def test_empty_report():
    result = summarize(ClaimExtractionResult(question=None, claims=[], mode="sentence"), [])
    stream = StringIO()
    print_result(result, Console(file=stream, width=160, color_system=None))
    assert "Groundedness: N/A" in stream.getvalue()
