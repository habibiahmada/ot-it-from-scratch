"""Retrieval half of RAG over the (fictional) Filler FX-200 manual.

Steps:
  1. split the manual into chunks, one per section;
  2. turn every chunk into a TF-IDF vector (a list of word weights);
  3. turn the question into a vector the same way;
  4. rank chunks by cosine similarity and keep the top k;
  5. build the prompt that would be sent to the LLM, with numbered sources.

Run:
    uv run --with scikit-learn python rag_search.py "Why does alarm A21 keep coming back?"

No API key and no network are needed: TF-IDF runs locally. In production you
would swap step 2 and 3 for an embedding model (see the README).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MANUAL = Path(__file__).parent / "manual" / "fx200-manual.md"
MIN_SCORE = 0.05  # below this a chunk shares almost no words with the question


@dataclass
class Chunk:
    source: str   # e.g. "FX-200 manual §5"
    title: str
    text: str


def load_chunks(path: Path = MANUAL) -> list[Chunk]:
    """One chunk per '## N. Title' section. Sections are short, so no further split."""
    chunks = []
    for block in re.split(r"^## ", path.read_text(), flags=re.M)[1:]:
        heading, _, body = block.partition("\n")
        num = heading.split(".")[0]
        body = " ".join(body.split())
        # Put the heading inside the text: it carries the alarm code and topic.
        chunks.append(Chunk(f"FX-200 manual §{num}", heading.strip(), f"{heading.strip()}. {body}"))
    return chunks


class Retriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        # The default token pattern keeps alarm codes such as "a21" as one word.
        # Bigrams let "air pressure" score higher than "air" and "pressure" apart.
        self.vec = TfidfVectorizer(lowercase=True, stop_words="english",
                                   ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vec.fit_transform(c.text for c in chunks)

    def search(self, question: str, k: int = 3) -> list[tuple[float, Chunk]]:
        q = self.vec.transform([question])
        scores = cosine_similarity(q, self.matrix)[0]
        best = scores.argsort()[::-1][:k]
        return [(float(scores[i]), self.chunks[i]) for i in best if scores[i] >= MIN_SCORE]


def build_prompt(question: str, hits: list[tuple[float, Chunk]]) -> str:
    sources = "\n\n".join(
        f'<source id="{i}" ref="{c.source}">\n{c.text}\n</source>'
        for i, (_, c) in enumerate(hits, start=1)
    )
    return (
        "Answer the operator's question using only the sources below. "
        "Cite sources as [1], [2]. If the sources do not contain the answer, say so.\n\n"
        f"{sources}\n\nQuestion: {question}"
    )


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    question = args[0] if args else "Why does alarm A21 keep coming back?"
    chunks = load_chunks()
    r = Retriever(chunks)
    print(f"{len(chunks)} chunks, vocabulary of {len(r.vec.vocabulary_)} terms")
    print(f"question: {question}\n")
    hits = r.search(question)
    if not hits:
        print("  no chunk scored above", MIN_SCORE, "-> answer: the manual does not cover this")
    for score, c in hits:
        print(f"  {score:.3f}  {c.source:18s} {c.title}")
    if "--prompt" in sys.argv:
        print("\n--- prompt that would be sent to the LLM ---")
        print(build_prompt(question, hits))


if __name__ == "__main__":
    main()
