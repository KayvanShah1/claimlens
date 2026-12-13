import os

import pytest

from claimlens.examples import load_examples
from claimlens.settings import CheckerSettings
from claimlens.verification.checker import Checker

pytestmark = pytest.mark.skipif(
    os.environ.get("CLAIMLENS_RUN_MODEL_TESTS") != "1",
    reason="Set CLAIMLENS_RUN_MODEL_TESTS=1 to run real ONNX inference.",
)


@pytest.fixture(scope="module")
def checker():
    instance = Checker(CheckerSettings(extraction_mode="sentence"))
    yield instance
    instance.close()


@pytest.mark.parametrize("example", load_examples()[:3], ids=lambda case: case.name)
def test_real_model_examples(checker, example):
    result = checker.check(example.reference, example.answer)
    assert [item.verdict for item in result.claims] == [item.verdict for item in example.claims]
    assert result.groundedness == sum(item.verdict == "SUPPORTED" for item in example.claims) / len(example.claims)
    assert result.model_dump()["ai_answer"] == example.answer


def test_indexed_evaluation_uses_document_evidence(checker):
    from claimlens.examples import IKEA_CASES_PATH

    evaluate_case = pytest.importorskip("evals.evaluator").evaluate_case
    if not checker.settings.documents_path.exists():
        pytest.skip("Requires the existing IKEA dataset and index")
    example = load_examples(IKEA_CASES_PATH)[0]
    result = evaluate_case(checker, example)
    for report in (result.reviewed_claim_results, result.end_to_end):
        assert report.model_dump()["ai_answer"] == example.answer
        chunk_ids = [chunk for item in report.claims for chunk in item.candidate_chunk_ids]
        assert chunk_ids
        assert all(chunk.startswith(f"{example.document_id}:") for chunk in chunk_ids)
