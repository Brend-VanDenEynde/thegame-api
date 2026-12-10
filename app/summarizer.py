"""Extractive TF-IDF summarizer.

No LLM and no external service: the most "central" sentences of a text are
selected and returned in their original order.
"""
from __future__ import annotations

import re
from typing import List

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# A sentence ends after . ! ? or … followed by whitespace; line breaks also split
# so that text without punctuation (lists, titles) still yields several units.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+|\n+")

METHOD = "tfidf-extractive"


def split_sentences(text: str) -> List[str]:
    """Split text into non-empty, whitespace-normalised sentences."""
    parts = _SENTENCE_SPLIT.split(text.strip())
    sentences = (" ".join(p.split()) for p in parts if p)
    return [s for s in sentences if s]


def summarize(text: str, max_sentences: int = 3) -> str:
    """Return the `max_sentences` most representative sentences of `text`.

    Each sentence is scored by the cosine similarity between its TF-IDF vector
    and the TF-IDF vector of the whole text. The selected sentences keep their
    original order. Edge cases:
      * empty / whitespace-only text -> ""
      * fewer sentences than requested (or a single sentence) -> the text as-is
      * text with no usable words (e.g. only symbols) -> first sentences
    """
    if max_sentences < 1:
        raise ValueError("max_sentences must be >= 1")

    sentences = split_sentences(text or "")
    if not sentences:
        return ""
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    try:
        vectorizer = TfidfVectorizer(sublinear_tf=True)
        sentence_vectors = vectorizer.fit_transform(sentences)
    except ValueError:  # empty vocabulary: nothing to score
        return " ".join(sentences[:max_sentences])

    document_vector = np.asarray(sentence_vectors.sum(axis=0))
    scores = cosine_similarity(sentence_vectors, document_vector).ravel()

    # Stable ranking: highest score first, earlier sentence wins ties.
    ranked = sorted(range(len(sentences)), key=lambda i: (-scores[i], i))
    chosen = sorted(ranked[:max_sentences])
    return " ".join(sentences[i] for i in chosen)
