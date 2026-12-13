import asyncio
import json

from deepeval.models import DeepEvalBaseLLM
from pydantic import BaseModel

from claimlens.llm.client import GroqClient
from claimlens.verification.prompts import EXTRACTION_EVALUATION_STEPS
from claimlens.verification.verdicts import judge_claims

__all__ = ["GroqJudgeModel", "judge_claims", "score_extraction"]


class GroqJudgeModel(DeepEvalBaseLLM):
    def __init__(self, client: GroqClient):
        self.client = client
        super().__init__(client.config.primary_model)

    def load_model(self):
        return self.client

    def get_model_name(self):
        return self.client.config.primary_model

    def generate(self, prompt: str, schema: type[BaseModel] | None = None):
        return self.client.generate(prompt, schema)

    async def a_generate(self, prompt: str, schema: type[BaseModel] | None = None):
        return await asyncio.to_thread(self.generate, prompt, schema)


def score_extraction(model: GroqJudgeModel, question, answer, expected_claims, actual_claims):
    """Judge semantic extraction quality independently of NLI and reference retrieval."""
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCase, SingleTurnParams

    metric = GEval(
        name="Claim Extraction Quality",
        evaluation_steps=EXTRACTION_EVALUATION_STEPS,
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT, SingleTurnParams.EXPECTED_OUTPUT],
        model=model,
        async_mode=False,
    )
    case = LLMTestCase(
        input=json.dumps({"question": question, "answer": answer}, ensure_ascii=False),
        actual_output=json.dumps([claim.model_dump() for claim in actual_claims], ensure_ascii=False),
        expected_output=json.dumps([claim.model_dump() for claim in expected_claims], ensure_ascii=False),
    )
    metric.measure(case, _show_indicator=False)
    return {"score": metric.score, "reason": metric.reason}
