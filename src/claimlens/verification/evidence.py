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
    """Rank by stemmed Jaccard, then compare how many claim terms each sentence matches."""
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

    scores = {}
    matches = {}
    for text in sentences:
        words = terms(text)
        matches[text] = len(query & words)
        scores[text] = matches[text] / max(1, len(query | words))

    best = sorted(scores, key=scores.get, reverse=True)[:2]
    if not best or not matches[best[0]]:
        return []

    # Longer paraphrases can contradict the claim despite a low Jaccard score.
    min_matches = matches[best[0]] / 3
    return [sentences[text].model_copy(update={"text": text}) for text in best if matches[text] >= min_matches]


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
