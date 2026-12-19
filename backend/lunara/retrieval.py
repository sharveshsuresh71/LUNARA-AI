"""Lightweight lexical retrieval (BM25) over document chunks, plus evidence verification.

No external vector service is required. BM25 is deterministic, dependency-free and
works well for study material where exact terms matter. Embeddings can be added later
behind the same `retrieve` interface.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from lunara.pdf_processing import Chunk

STOPWORDS = frozenset(
    "a an and are as at be been but by can did do does for from had has have how i in into is it its "
    "of on or our so that the their them then there these they this to was we were what when where which "
    "who why will with you your about explain give tell me please short simple words".split()
)
_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    tokens = _TOKEN.findall(text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.doc_tokens = [tokenize(c.text) for c in chunks]
        self.doc_len = [len(t) for t in self.doc_tokens]
        self.avgdl = (sum(self.doc_len) / len(self.doc_len)) if self.doc_len else 0.0
        df: Counter[str] = Counter()
        for toks in self.doc_tokens:
            df.update(set(toks))
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(t) for t in self.doc_tokens]

    def search(self, query: str, top_k: int = 5, min_score: float = 0.0) -> list[ScoredChunk]:
        q_terms = set(tokenize(query))
        if not q_terms or not self.chunks:
            return []
        scores: list[ScoredChunk] = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            dl = self.doc_len[i]
            for term in q_terms:
                f = tf.get(term)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
                s += self.idf.get(term, 0.0) * f * (self.k1 + 1) / denom
            if s > min_score:
                scores.append(ScoredChunk(self.chunks[i], s))
        scores.sort(key=lambda x: x.score, reverse=True)
        return scores[:top_k]

    def spread_sample(self, budget_chars: int) -> list[Chunk]:
        """Evenly sample chunks across the whole document within a character budget.

        Used for summaries and quizzes so long documents are represented end to end.
        """
        if not self.chunks:
            return []
        total = sum(len(c.text) for c in self.chunks)
        if total <= budget_chars:
            return list(self.chunks)
        stride = max(1, math.ceil(total / budget_chars))
        picked, used = [], 0
        for i, c in enumerate(self.chunks):
            if i % stride == 0 and used + len(c.text) <= budget_chars:
                picked.append(c)
                used += len(c.text)
        return picked


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().strip("\"'“”‘’").strip().lower()


def find_quote(quote: str, chunks: list[Chunk]) -> Chunk | None:
    """Return the chunk containing `quote` (whitespace/case-insensitive), or None.

    This is the anti-fabrication check: a quotation is accepted only if it really
    appears in the extracted document text. The stored text is returned to the UI,
    never the model's version.
    """
    needle = _squash(quote)
    if len(needle) < 12:  # too short to be a meaningful, verifiable quotation
        return None
    for c in chunks:
        if needle in _squash(c.text):
            return c
    return None
