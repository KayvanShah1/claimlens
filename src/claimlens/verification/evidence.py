import re
from collections.abc import Callable

from claimlens.settings import ReferenceSettings
from claimlens.verification.models import Evidence

EvidenceSource = Callable[[str], list[Evidence]]


def raw_reference(reference: str) -> EvidenceSource:
    if not reference.strip():
        raise ValueError("Reference must not be empty")
    return lambda _: [Evidence(chunk_id="reference", text=reference)]


def focused_sentences(claim: str, candidates: list[Evidence]) -> list[Evidence]:
    """Keep a second distinct sentence so the local model can still find conflicting evidence."""
    from nltk.stem.snowball import EnglishStemmer
    from nltk.tokenize import PunktSentenceTokenizer

    stemmer = EnglishStemmer()
    tokenizer = PunktSentenceTokenizer()

    def terms(text):
        return {stemmer.stem(word) for word in re.findall(r"\w+", text.casefold())}

    query = terms(claim)
    sentences = {}
    for candidate in candidates:
        for line in candidate.text.splitlines():
            # A heading or navigation link alone cannot establish a policy.
            if re.match(r"^(?:[*+-]\s+)?#+\s", line.strip()) or re.fullmatch(r"\[.*\]\(.*\)", line.strip()):
                continue
            for sentence in tokenizer.tokenize(line.strip()):
                text = sentence.strip(" #*+\t")
                if text:
                    sentences.setdefault(text, candidate)

    def overlap(text):
        words = terms(text)
        return len(query & words) / max(1, len(query | words))

    best = sorted(sentences, key=overlap, reverse=True)[:2]
    return [sentences[text].model_copy(update={"text": text}) for text in best]


class IndexedReference:
    """Document-scoped hybrid search, with a lazily reused embedding model."""

    def __init__(self, config: ReferenceSettings):
        self.config = config
        self.embedding = None

    def search(self, document_id: str, claim: str) -> list[Evidence]:
        from claimlens.reference.embeddings import embedding_model
        from claimlens.retrieval import retrieve

        if self.embedding is None:
            self.embedding = embedding_model(self.config)
        rows = retrieve(self.config, claim, document_id, self.embedding)
        # search_text also contains a generated breadcrumb. Cite only the original passage.
        return [Evidence(chunk_id=row["chunk_id"], text=row["text"], source_url=row["source_url"]) for row in rows]

    def for_document(self, document_id: str) -> EvidenceSource:
        return lambda claim: self.search(document_id, claim)
