import json
from types import SimpleNamespace

import pytest

from claimlens.verification.models import Claim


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


def test_judge_recovers_source_whitespace_but_rejects_changed_words(monkeypatch):
    monkeypatch.setenv("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
    judge_claims = pytest.importorskip("evals.judge").judge_claims
    reference = "Unopened\u00a0products can be returned."
    claim = Claim(claim_num=1, text="Unopened products can be returned.", source_text="Yes.", ambiguous=False)

    class StaticJudge:
        def __init__(self, excerpt):
            self.excerpt = excerpt

        def generate(self, prompt, schema):
            return schema.model_validate(
                {"verdicts": [{"claim_num": 1, "verdict": "SUPPORTED", "reason": "Policy", "evidence": self.excerpt}]}
            )

    result = judge_claims(StaticJudge("Unopened products can be returned."), reference, [claim])
    assert result[0].evidence == reference
    with pytest.raises(ValueError, match="verbatim reference excerpt"):
        judge_claims(StaticJudge("All products can be returned."), reference, [claim])
