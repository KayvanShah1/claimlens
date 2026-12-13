from rich.console import Console
from rich.table import Table
from rich.text import Text

from claimlens.verification.models import GroundednessResult, Verdict


def print_result(result: GroundednessResult, console: Console, *, title: str = "Groundedness report") -> None:
    colors = {
        Verdict.SUPPORTED: "green",
        Verdict.CONTRADICTED: "red",
        Verdict.UNSUPPORTED: "yellow",
        Verdict.NEEDS_REVIEW: "magenta",
    }
    table = Table(title=title, show_lines=True)
    table.add_column("#", justify="right", no_wrap=True)
    table.add_column("Claim", ratio=3)
    table.add_column("Verdict", no_wrap=True)
    table.add_column("Evidence", ratio=3)
    table.add_column("Reason", ratio=2)
    for item in result.claims:
        evidence = "\n\n".join(
            f"{source.text}\nSource: {source.source_url or source.chunk_id}" for source in item.evidence
        )
        table.add_row(
            str(item.claim.claim_num),
            Text(item.claim.text),
            Text(item.verdict.value, style=colors[item.verdict]),
            Text(evidence or "—"),
            Text(item.reason),
        )
    console.print(table)
    score = "N/A" if result.groundedness is None else f"{result.groundedness:.2%}"
    supported = result.counts.get(Verdict.SUPPORTED, 0)
    console.print(f"Groundedness: {score} ({supported}/{len(result.claims)} supported)")
    console.print(" | ".join(f"{verdict.value}: {result.counts.get(verdict, 0)}" for verdict in Verdict))
    console.print(f"Extraction: {result.extraction_mode}")
    console.print(" | ".join(f"{stage}: {value:.1f} ms" for stage, value in result.timings_ms.items()))


def main() -> None:
    import argparse
    import json
    from pathlib import Path

    from claimlens.examples import load_examples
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
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use local extraction and NLI. Otherwise configured Groq receives the answer and reference passages.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of tables")
    args = parser.parse_args()
    console = Console()
    if not args.examples and args.answer is None and args.answer_file is None:
        parser.error("Provide --answer or --answer-file")
    settings = CheckerSettings(**({"extraction_mode": "sentence"} if args.offline else {}))
    with Checker(settings) as checker:
        if args.examples:
            results = []
            for example in load_examples():
                result = checker.check(example.reference, example.answer, question=example.question)
                results.append(
                    {
                        "case": example.name,
                        "expected": [claim.model_dump() for claim in example.claims],
                        "result": result.model_dump(mode="json"),
                    }
                )
                if not args.json:
                    print_result(result, console, title=f"Case: {example.name}")
                    console.print("Expected: " + ", ".join(claim.verdict.value for claim in example.claims))
            if args.json:
                print(json.dumps(results, indent=2, ensure_ascii=True))
        else:
            text = args.answer_file.read_text(encoding="utf-8") if args.answer_file else args.answer
            if args.document_id:
                result = checker.check_document(args.document_id, text, question=args.question)
            else:
                result = checker.check(args.reference.read_text(encoding="utf-8"), text, question=args.question)
            if args.json:
                print(json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=True))
            else:
                print_result(result, console)


if __name__ == "__main__":
    main()
