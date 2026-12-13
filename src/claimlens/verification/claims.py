"""Extract assertions from the answer, never from the reference."""

import json
from typing import Protocol

from claimlens.verification.models import Claim, ClaimExtractionResult, ExtractionOutput
from claimlens.verification.prompts import EXTRACTION_PROMPT


class ClaimGenerator(Protocol):
    def generate(self, prompt: str, schema: type[ExtractionOutput]) -> ExtractionOutput: ...


def _sentence_claims(answer: str) -> list[Claim]:
    # Deliberately simple offline baseline; no contextual decomposition.
    from nltk.tokenize import PunktSentenceTokenizer

    return [
        Claim(claim_num=i, text=text, source_text=text, ambiguous=False)
        for i, text in enumerate(PunktSentenceTokenizer().tokenize(answer.strip()), 1)
    ]


def _contextual_claims(answer: str, question: str | None, client: ClaimGenerator) -> list[Claim]:
    prompt = EXTRACTION_PROMPT + "\n" + json.dumps({"question": question, "answer": answer}, ensure_ascii=False)
    output = client.generate(prompt, ExtractionOutput)
    claims = []
    for number, item in enumerate(output.claims, 1):
        if not item.text.strip() or not item.source_text.strip() or item.source_text not in answer:
            raise ValueError("Extractor returned an empty claim or a non-verbatim source excerpt")
        claims.append(Claim(claim_num=number, **item.model_dump()))
    return claims


def extract_claims(
    answer: str, question: str | None = None, *, client: ClaimGenerator | None = None
) -> ClaimExtractionResult:
    if not answer.strip():
        raise ValueError("Answer must not be empty")
    return ClaimExtractionResult(
        question=question,
        claims=_contextual_claims(answer, question, client) if client is not None else _sentence_claims(answer),
        mode="groq" if client is not None else "sentence",
    )
