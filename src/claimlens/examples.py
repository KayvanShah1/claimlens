"""Handwritten fictional policies; these are not statements about IKEA."""

from pydantic import BaseModel

from claimlens.verification.models import Verdict


class GoldClaim(BaseModel):
    text: str
    source_text: str
    verdict: Verdict
    evidence: str | None = None


class Example(BaseModel):
    name: str
    reference: str
    answer: str
    question: str | None = None
    claims: list[GoldClaim]


EXAMPLES = [
    Example(
        name="supported",
        reference="Unopened lamps can be returned within 30 days with a receipt.",
        answer="Unopened lamps can be returned within 30 days with a receipt.",
        claims=[
            GoldClaim(
                text="Unopened lamps can be returned within 30 days with a receipt.",
                source_text="Unopened lamps can be returned within 30 days with a receipt.",
                verdict="SUPPORTED",
                evidence="Unopened lamps can be returned within 30 days with a receipt.",
            )
        ],
    ),
    Example(
        name="unsupported",
        reference="Customers must present a receipt when returning a lamp.",
        answer="Customers earn 100 loyalty points for each returned lamp.",
        claims=[
            GoldClaim(
                text="Customers earn 100 loyalty points for each returned lamp.",
                source_text="Customers earn 100 loyalty points for each returned lamp.",
                verdict="UNSUPPORTED",
            )
        ],
    ),
    Example(
        name="mixed",
        reference="Returns are accepted within 30 days. Return shipping costs $10.",
        answer="Returns are accepted within 30 days. Return shipping is free. Refunds arrive in 48 hours.",
        claims=[
            GoldClaim(
                text="Returns are accepted within 30 days.",
                source_text="Returns are accepted within 30 days.",
                verdict="SUPPORTED",
                evidence="Returns are accepted within 30 days.",
            ),
            GoldClaim(
                text="Return shipping is free.",
                source_text="Return shipping is free.",
                verdict="CONTRADICTED",
                evidence="Return shipping costs $10.",
            ),
            GoldClaim(
                text="Refunds arrive in 48 hours.",
                source_text="Refunds arrive in 48 hours.",
                verdict="UNSUPPORTED",
            ),
        ],
    ),
    Example(
        name="context",
        question="Can I return my customized sofa?",
        reference="Customized sofas cannot be returned. Standard sofas can be returned within 30 days.",
        answer="Yes, within 30 days.",
        claims=[
            GoldClaim(
                text="A customized sofa can be returned within 30 days.",
                source_text="Yes, within 30 days.",
                verdict="CONTRADICTED",
                evidence="Customized sofas cannot be returned.",
            )
        ],
    ),
    Example(
        name="condition",
        reference="Only unopened lamps are eligible for refunds.",
        answer="All lamps are eligible for refunds.",
        claims=[
            GoldClaim(
                text="All lamps are eligible for refunds.",
                source_text="All lamps are eligible for refunds.",
                verdict="CONTRADICTED",
                evidence="Only unopened lamps are eligible for refunds.",
            )
        ],
    ),
]
