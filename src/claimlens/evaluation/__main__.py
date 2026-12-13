"""Compare reviewed labels, local NLI and an optional independent LLM judge."""

import argparse
import json
import os
from collections import Counter
from statistics import mean

import numpy as np
from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, f1_score, recall_score

from claimlens.examples import EXAMPLES
from claimlens.llm.client import GroqClient
from claimlens.settings import CheckerSettings
from claimlens.verification.checker import Checker
from claimlens.verification.models import Claim, ClaimExtractionResult, Evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge", action="store_true", help="Use the Groq-backed DeepEval judge")
    parser.add_argument("--offline", action="store_true", help="Use the sentence extraction baseline")
    args = parser.parse_args()
    settings = CheckerSettings(**({"extraction_mode": "sentence"} if args.offline else {}))
    checker = Checker(settings)
    judge_client = GroqClient(settings.groq) if args.judge else None
    judge = None
    if judge_client is not None:
        os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
        from claimlens.evaluation.judge import GroqJudgeModel, judge_claims, score_extraction

        judge = GroqJudgeModel(judge_client)

    expected, predicted, judged, errors, timings, cases = [], [], [], [], [], []
    extraction_judge_scores = []
    exact_matches = extracted_count = gold_count = evidence_hits = evidence_total = 0
    try:
        for example in EXAMPLES:
            gold = ClaimExtractionResult(
                question=example.question,
                mode="reviewed",
                claims=[
                    Claim(claim_num=i, text=item.text, source_text=item.source_text, ambiguous=False)
                    for i, item in enumerate(example.claims, 1)
                ],
            )
            component = checker.verify(
                gold, lambda _: [Evidence(chunk_id="reference", text=example.reference)]
            )
            end_to_end = checker.check(example.reference, example.answer, question=example.question)
            labels = [item.verdict for item in example.claims]
            expected.extend(labels)
            predicted.extend(item.verdict for item in component.claims)
            gold_score = labels.count("SUPPORTED") / len(labels)
            if end_to_end.groundedness is not None:
                errors.append(abs(end_to_end.groundedness - gold_score))
            timings.append(sum(end_to_end.timings_ms[key] for key in ("extraction", "verification")))

            # This strict lexical baseline is not semantic claim-alignment accuracy.
            def normalize(text):
                return " ".join(text.casefold().split())

            gold_texts = Counter(normalize(item.text) for item in gold.claims)
            extracted = Counter(normalize(item.claim.text) for item in end_to_end.claims)
            exact_matches += sum((gold_texts & extracted).values())
            gold_count += sum(gold_texts.values())
            extracted_count += sum(extracted.values())

            for item, result in zip(example.claims, component.claims, strict=True):
                if item.evidence is not None:
                    evidence_total += 1
                    evidence_hits += any(item.evidence in evidence.text for evidence in result.evidence)

            row = {
                "case": example.name,
                "gold_groundedness": gold_score,
                "reviewed_claim_results": component.model_dump(mode="json"),
                "end_to_end": end_to_end.model_dump(mode="json"),
            }
            if judge is not None:
                verdicts = judge_claims(judge, example.reference, gold.claims)
                judged.extend(item.verdict for item in verdicts)
                row["judge"] = [item.model_dump(mode="json") for item in verdicts]
                row["extraction_judge"] = score_extraction(
                    judge, example.question, example.answer, gold.claims,
                    [item.claim for item in end_to_end.claims],
                )
                extraction_judge_scores.append(row["extraction_judge"]["score"])
            cases.append(row)

        classes = sorted(set(expected) | set(predicted) | set(judged))
        precision = exact_matches / extracted_count if extracted_count else 0
        recall = exact_matches / gold_count if gold_count else 0
        metrics = {
            "cases": len(cases),
            "claim_labels": classes,
            "reviewed_claim_accuracy": accuracy_score(expected, predicted),
            "reviewed_claim_macro_f1": f1_score(expected, predicted, labels=classes, average="macro", zero_division=0),
            "per_class_recall": dict(zip(classes, recall_score(
                expected, predicted, labels=classes, average=None, zero_division=0
            ).tolist(), strict=True)),
            "confusion_matrix": confusion_matrix(expected, predicted, labels=classes).tolist(),
            "end_to_end_groundedness_mae": mean(errors) if errors else None,
            "groundedness_score_coverage": len(errors) / len(cases),
            "exact_claim_precision": precision,
            "exact_claim_recall": recall,
            "exact_claim_f1": 2 * precision * recall / (precision + recall) if precision + recall else 0,
            "cited_evidence_hit_rate": evidence_hits / evidence_total if evidence_total else None,
            "mean_checker_ms": mean(timings),
            "p50_checker_ms": float(np.percentile(timings, 50)),
            "p95_checker_ms": float(np.percentile(timings, 95)),
            "extraction_tokens": (
                {"input": checker.client.input_tokens, "output": checker.client.output_tokens}
                if checker.client else None
            ),
        }
        if judged:
            metrics.update(
                extraction_geval_mean=mean(extraction_judge_scores),
                judge_macro_f1=f1_score(expected, judged, labels=classes, average="macro", zero_division=0),
                checker_judge_kappa=cohen_kappa_score(predicted, judged),
                judge_tokens={"input": judge_client.input_tokens, "output": judge_client.output_tokens},
            )
        print(json.dumps({"metrics": metrics, "cases": cases}, indent=2, ensure_ascii=True))
    finally:
        checker.close()
        if judge_client is not None:
            judge_client.close()


if __name__ == "__main__":
    main()
