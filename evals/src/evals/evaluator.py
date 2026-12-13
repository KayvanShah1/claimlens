"""Run the same cases against reviewed claims and the full checker."""

from claimlens.examples import Example
from claimlens.verification.checker import Checker
from claimlens.verification.evidence import raw_reference
from claimlens.verification.models import Claim, ClaimExtractionResult

from evals.models import CaseResult


def evaluate_case(checker: Checker, example: Example, *, judge=None) -> CaseResult:
    gold = ClaimExtractionResult(
        question=example.question,
        mode="reviewed",
        claims=[
            Claim(claim_num=i, text=item.text, source_text=item.source_text, ambiguous=False)
            for i, item in enumerate(example.claims, 1)
        ],
    )
    component = checker.verify(gold, raw_reference(example.reference))
    end_to_end = checker.check(example.reference, example.answer, question=example.question)
    result = CaseResult(example=example, reviewed_claim_results=component, end_to_end=end_to_end)
    if judge is not None:
        from evals.judge import judge_claims, score_extraction

        result.judge = judge_claims(judge, example.reference, gold.claims)
        result.extraction_judge = score_extraction(
            judge, example.question, example.answer, gold.claims,
            [item.claim for item in end_to_end.claims],
        )
    return result


def evaluate(checker: Checker, examples: list[Example], *, judge=None) -> list[CaseResult]:
    if not examples or any(not example.claims for example in examples):
        raise ValueError("Evaluation requires at least one case and reviewed claims for each case")
    return [evaluate_case(checker, example, judge=judge) for example in examples]
