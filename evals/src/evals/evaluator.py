from hashlib import sha256

from claimlens.examples import Example
from claimlens.reference.models import read_manifest
from claimlens.verification.checker import Checker
from claimlens.verification.evidence import raw_reference
from claimlens.verification.models import Claim, ClaimExtractionResult
from evals.models import CaseResult


def evaluate_case(checker: Checker, example: Example, *, judge=None) -> CaseResult:
    gold = ClaimExtractionResult(
        question=example.question,
        ai_answer=example.answer,
        mode="reviewed",
        claims=[
            Claim(claim_num=i, text=item.text, source_text=item.source_text, ambiguous=False)
            for i, item in enumerate(example.claims, 1)
        ],
    )
    reference = example.reference
    if example.document_id is not None:
        document = next(
            (item for item in read_manifest(checker.settings) if item.document_id == example.document_id), None
        )
        if document is None:
            raise ValueError(f"Unknown evaluation document: {example.document_id}")
        reference = (checker.settings.dataset_dir / document.file).read_text(encoding="utf-8")
        digest = sha256(reference.encode("utf-8")).hexdigest()
        if digest != document.sha256 or (example.document_sha256 is not None and digest != example.document_sha256):
            raise ValueError(f"Evaluation document hash mismatch: {example.document_id}")
        source = checker.indexed_reference.for_document(example.document_id)
    else:
        source = raw_reference(reference)
    component = checker.verify(gold, source)
    end_to_end = (
        checker.check_document(example.document_id, example.answer, question=example.question)
        if example.document_id is not None
        else checker.check(reference, example.answer, question=example.question)
    )
    result = CaseResult(example=example, reviewed_claim_results=component, end_to_end=end_to_end)
    if judge is not None:
        from evals.judge import judge_claims, score_extraction

        # Groq cannot independently judge its own verdicts. Still assess extraction quality.
        if not checker.verify_with_groq:
            if example.document_id is None:
                result.judge = judge_claims(judge, reference, gold.claims)
            else:
                # Use the same scoped hybrid search as verification. Full policies can exceed the API limit.
                result.judge = [
                    judge_claims(judge, "\n\n".join(item.text for item in source(claim.text)), [claim])[0]
                    for claim in gold.claims
                ]
        result.extraction_judge = score_extraction(
            judge,
            example.question,
            example.answer,
            gold.claims,
            [item.claim for item in end_to_end.claims],
        )
    return result


def evaluate(checker: Checker, examples: list[Example], *, judge=None) -> list[CaseResult]:
    if not examples or any(not example.claims for example in examples):
        raise ValueError("Evaluation requires at least one case and reviewed claims for each case")
    return [evaluate_case(checker, example, judge=judge) for example in examples]
