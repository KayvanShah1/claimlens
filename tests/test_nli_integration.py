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
