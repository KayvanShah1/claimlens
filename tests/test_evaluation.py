import json
from types import SimpleNamespace

import pytest

from claimlens.settings import CheckerSettings
from claimlens.verification.checker import Checker
from claimlens.verification.models import Claim, ClaimExtractionResult, Evidence, Verdict


def test_geval_with_installed_deepeval(monkeypatch):
    monkeypatch.setenv("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
    monkeypatch.setenv("DEEPEVAL_FILE_SYSTEM", "READ_ONLY")
    pytest.importorskip("deepeval")
    from evals.judge import GroqJudgeModel, score_extraction

    requests = []

    class StaticClient:
        config = SimpleNamespace(primary_model="test-judge")

        def generate(self, prompt, schema=None):
            requests.append(prompt)
            return schema.model_validate({"score": 10, "reason": "All claims are preserved."})

    claim = Claim(claim_num=1, text="Returns are free.", source_text="Returns are free.", ambiguous=False)
    result = score_extraction(GroqJudgeModel(StaticClient()), None, claim.text, [claim], [claim])
    assert result == {"score": 1.0, "reason": "All claims are preserved."}
    assert len(requests) == 1


def test_console_logs_preserve_json_stdout(capsys, monkeypatch):
    from cl_utils import logger as logger_module

    monkeypatch.setattr(logger_module.settings.logging, "console_enabled", True)
    monkeypatch.setattr(logger_module.settings.logging, "file_enabled", False)
    logger = logger_module.get_logger("test.json_stdout")
    try:
        logger.warning("diagnostic")
        print(json.dumps({"status": "ok"}))
        captured = capsys.readouterr()
        assert json.loads(captured.out) == {"status": "ok"}
        assert "diagnostic" in captured.err
    finally:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()


def test_verifier_rejects_changed_words_and_continues_with_original_passage():
    other = Evidence(chunk_id="other", text="Bring your receipt.")
    source = Evidence(chunk_id="policy", text="Unopened\u00a0products can be **returned**.")
    first = Claim(claim_num=1, text="All products can be returned.", source_text="Yes.", ambiguous=False)
    second = Claim(claim_num=2, text="Unopened products can be returned.", source_text="Yes.", ambiguous=False)
    replies = iter([(1, first.text), (2, f'"{second.text}"')])

    class StaticJudge:
        def generate(self, prompt, schema):
            assert "source_text" not in prompt
            number, excerpt = next(replies)
            return schema.model_validate(
                {
                    "verdicts": [
                        {"claim_num": number, "verdict": Verdict.SUPPORTED, "reason": "Policy", "evidence": excerpt}
                    ]
                }
            )

    checker = Checker(CheckerSettings(extraction_mode="groq"), client=StaticJudge())
    extraction = ClaimExtractionResult(question=None, mode="groq", claims=[first, second])
    result = checker.verify(extraction, lambda _: [other, source])
    rejected, accepted = result.claims
    assert rejected.verdict == Verdict.NEEDS_REVIEW
    assert not rejected.evidence
    assert accepted.verdict == Verdict.SUPPORTED
    assert accepted.evidence == [source]
    assert result.groundedness == 0.5
