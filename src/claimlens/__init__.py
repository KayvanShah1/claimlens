"""Public ClaimLens API."""


def main() -> None:
    from claimlens.cli import main as run

    run()


def check_groundedness(reference: str, answer: str, *, question: str | None = None, settings=None):
    from claimlens.verification.checker import check_groundedness as check

    return check(reference, answer, question=question, settings=settings)
