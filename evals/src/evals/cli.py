import argparse
import json
import os
from contextlib import ExitStack
from pathlib import Path

from claimlens.examples import DEFAULT_CASES_PATH, load_examples
from claimlens.llm.client import GroqClient
from claimlens.settings import CheckerSettings
from claimlens.verification.checker import Checker
from evals.evaluator import evaluate
from evals.metrics import summarize


def _tokens(client: GroqClient | None) -> dict | None:
    return {"input": client.input_tokens, "output": client.output_tokens} if client else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate claim extraction and verification.")
    parser.add_argument(
        "--cases", type=Path, default=DEFAULT_CASES_PATH, help="Dataset (default: handwritten examples)"
    )
    parser.add_argument(
        "--judge", action="store_true", help="Use G-Eval on extraction and Groq to assess local verdicts"
    )
    parser.add_argument("--offline", action="store_true", help="Run the checker locally. --judge still uses Groq.")
    args = parser.parse_args()
    settings = CheckerSettings(**({"extraction_mode": "sentence"} if args.offline else {}))

    with ExitStack() as stack:
        checker = stack.enter_context(Checker(settings))
        judge_client = judge = None
        if args.judge:
            os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
            from evals.judge import GroqJudgeModel

            judge_client = stack.enter_context(GroqClient(settings.groq))
            judge = GroqJudgeModel(judge_client)

        cases = evaluate(checker, load_examples(args.cases), judge=judge)
        metrics = summarize(cases)
        metrics["checker_tokens"] = _tokens(checker.client)
        if judge_client is not None:
            metrics["judge_tokens"] = _tokens(judge_client)
        print(json.dumps({"metrics": metrics, "cases": [case.model_dump(mode="json") for case in cases]}, indent=2))


if __name__ == "__main__":
    main()
