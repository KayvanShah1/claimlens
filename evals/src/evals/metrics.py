"""Deterministic metrics over completed evaluations, with no LLM calls."""

from collections import Counter
from statistics import mean

import numpy as np
from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, f1_score, recall_score

from evals.models import CaseResult


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def extraction_metrics(cases: list[CaseResult]) -> dict:
    matches = actual_count = expected_count = 0
    for case in cases:
        expected = Counter(_normalize(item.text) for item in case.example.claims)
        actual = Counter(_normalize(item.claim.text) for item in case.end_to_end.claims)
        matches += sum((expected & actual).values())
        actual_count += sum(actual.values())
        expected_count += sum(expected.values())
    precision = matches / actual_count if actual_count else 0.0
    recall = matches / expected_count if expected_count else 0.0
    return {
        "exact_claim_precision": precision,
        "exact_claim_recall": recall,
        "exact_claim_f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def verification_metrics(cases: list[CaseResult]) -> dict:
    expected = [claim.verdict for case in cases for claim in case.example.claims]
    predicted = [claim.verdict for case in cases for claim in case.reviewed_claim_results.claims]
    classes = sorted(set(expected) | set(predicted))
    recalls = recall_score(expected, predicted, labels=classes, average=None, zero_division=0)
    metrics = {
        "claim_labels": classes,
        "reviewed_claim_accuracy": float(accuracy_score(expected, predicted)),
        "reviewed_claim_macro_f1": float(f1_score(expected, predicted, labels=classes, average="macro", zero_division=0)),
        "per_class_recall": dict(zip(classes, recalls.tolist(), strict=True)),
        "confusion_matrix": confusion_matrix(expected, predicted, labels=classes).tolist(),
    }
    judged = [item.verdict for case in cases for item in (case.judge or [])]
    if judged:
        if len(judged) != len(expected):
            raise ValueError("Judge results must align with all reviewed claims")
        kappa = float(cohen_kappa_score(predicted, judged))
        metrics.update(
            judge_macro_f1=float(f1_score(expected, judged, average="macro", zero_division=0)),
            checker_judge_kappa=kappa if np.isfinite(kappa) else None,
            extraction_geval_mean=mean(
                case.extraction_judge["score"] for case in cases if case.extraction_judge is not None
            ),
        )
    return metrics


def end_to_end_metrics(cases: list[CaseResult]) -> dict:
    errors = [
        abs(case.end_to_end.groundedness - case.gold_groundedness)
        for case in cases if case.end_to_end.groundedness is not None
    ]
    cited = [
        any(gold.evidence in evidence.text for evidence in result.evidence)
        for case in cases
        for gold, result in zip(case.example.claims, case.reviewed_claim_results.claims, strict=True)
        if gold.evidence is not None
    ]
    timings = [
        case.end_to_end.timings_ms["extraction"] + case.end_to_end.timings_ms["verification"] for case in cases
    ]
    return {
        "end_to_end_groundedness_mae": mean(errors) if errors else None,
        "groundedness_score_coverage": len(errors) / len(cases),
        "cited_evidence_hit_rate": mean(cited) if cited else None,
        "mean_checker_ms": mean(timings),
        "p50_checker_ms": float(np.percentile(timings, 50)),
        "p95_checker_ms": float(np.percentile(timings, 95)),
    }


def summarize(cases: list[CaseResult]) -> dict:
    return {
        "cases": len(cases),
        **extraction_metrics(cases),
        **verification_metrics(cases),
        **end_to_end_metrics(cases),
    }
