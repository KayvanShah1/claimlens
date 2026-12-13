def main() -> None:
    import argparse
    import json
    from pathlib import Path

    from claimlens.examples import EXAMPLES
    from claimlens.settings import CheckerSettings
    from claimlens.verification.checker import Checker

    parser = argparse.ArgumentParser(description="Check an AI answer against a reference document.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--reference", type=Path, help="Reference text file")
    source.add_argument("--document-id", help="Reference document in the existing IKEA index")
    source.add_argument("--examples", action="store_true", help="Run the handwritten example cases")
    answer = parser.add_mutually_exclusive_group()
    answer.add_argument("--answer", help="Answer text")
    answer.add_argument("--answer-file", type=Path, help="Answer text file")
    parser.add_argument("--question", help="Optional customer question")
    parser.add_argument("--offline", action="store_true", help="Use the sentence baseline instead of Groq")
    args = parser.parse_args()
    if not args.examples and args.answer is None and args.answer_file is None:
        parser.error("Provide --answer or --answer-file")
    settings = CheckerSettings(**({"extraction_mode": "sentence"} if args.offline else {}))
    checker = Checker(settings)
    try:
        if args.examples:
            results = []
            for example in EXAMPLES:
                result = checker.check(example.reference, example.answer, question=example.question)
                results.append(
                    {
                        "case": example.name,
                        "expected": [claim.model_dump() for claim in example.claims],
                        "result": result.model_dump(mode="json"),
                    }
                )
            print(json.dumps(results, indent=2, ensure_ascii=True))
        else:
            text = args.answer_file.read_text(encoding="utf-8") if args.answer_file else args.answer
            if args.document_id:
                result = checker.check_document(args.document_id, text, question=args.question)
            else:
                result = checker.check(args.reference.read_text(encoding="utf-8"), text, question=args.question)
            print(json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=True))
    finally:
        checker.close()


def check_groundedness(reference: str, answer: str, *, question: str | None = None, settings=None):
    from claimlens.verification.checker import check_groundedness as check

    return check(reference, answer, question=question, settings=settings)
