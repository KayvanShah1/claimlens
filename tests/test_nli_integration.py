import os

import pytest
from cl_utils.settings import PROJECT_ROOT

from claimlens.examples import load_examples
from claimlens.settings import CheckerSettings
from claimlens.verification.checker import Checker
from claimlens.verification.models import Verdict

pytestmark = pytest.mark.skipif(
    os.environ.get("CLAIMLENS_RUN_MODEL_TESTS") != "1",
    reason="Set CLAIMLENS_RUN_MODEL_TESTS=1 to run real ONNX inference.",
)


@pytest.fixture(scope="module")
def checker():
    instance = Checker(CheckerSettings(extraction_mode="sentence"))
    yield instance
    instance.close()


@pytest.mark.parametrize("example", load_examples(), ids=lambda case: case.name)
def test_real_model_examples(checker, example):
    result = checker.check(example.reference, example.answer)
    assert [item.verdict for item in result.claims] == [item.verdict for item in example.claims]
    assert result.groundedness == sum(item.verdict == Verdict.SUPPORTED for item in example.claims) / len(
        example.claims
    )
    assert result.model_dump()["ai_answer"] == example.answer


def test_indexed_evaluation_uses_document_evidence(checker):
    from claimlens.examples import IKEA_CASES_PATH

    evaluate_case = pytest.importorskip("evals.evaluator").evaluate_case
    if not checker.settings.documents_path.exists():
        pytest.skip("Requires the existing IKEA dataset and index")
    example = next(case for case in load_examples(IKEA_CASES_PATH) if case.name == "unopened_return_window")
    result = evaluate_case(checker, example)
    for report in (result.reviewed_claim_results, result.end_to_end):
        assert report.model_dump()["ai_answer"] == example.answer
        (result_claim,) = report.claims
        assert result_claim.verdict == example.claims[0].verdict
        assert any(example.claims[0].evidence in item.text for item in result_claim.evidence)
        assert all(chunk.startswith(f"{example.document_id}:") for chunk in result_claim.candidate_chunk_ids)
        assert all(item.chunk_id in result_claim.candidate_chunk_ids for item in result_claim.evidence)


def test_real_model_standalone_policy(checker):
    fixture = PROJECT_ROOT / "tests" / "fixtures" / "standalone"
    reference = (fixture / "policy.txt").read_text(encoding="utf-8")
    answer = (fixture / "answer.txt").read_text(encoding="utf-8")
    result = checker.check(reference, answer)
    expected = [
        Verdict.SUPPORTED,
        Verdict.CONTRADICTED,
        Verdict.SUPPORTED,
        Verdict.UNSUPPORTED,
    ]
    actual = [item.verdict for item in result.claims]
    # Only the documented scope error is expected. Other regressions must fail.
    if actual == [Verdict.NEEDS_REVIEW, *expected[1:]]:
        assert [item.text for item in result.claims[0].evidence] == reference.splitlines()[:2]
        assert result.groundedness == 0.25
        pytest.xfail("MiniLM treats the customized-product restriction as contradicting the unopened-product rule")
    assert actual == expected
    assert result.groundedness == 0.5
