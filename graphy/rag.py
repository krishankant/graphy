"""Plain RAG, the baseline: split documents into chunks, embed them, return the
chunks most similar to the question. GraphRAG is measured against this.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Chunk:
    id: str
    doc: str
    text: str


def load_chunks(docs_dir: str | Path) -> list[Chunk]:
    """One chunk per paragraph, each prefixed with its document's title.

    The documents are short and each paragraph is about one thing, so a
    paragraph is the natural unit (the same split raggy's week 4 calls structural).
    """
    chunks = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        text = path.read_text()
        title = text.splitlines()[0].lstrip("# ").strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        n, carry = 0, ""
        for p in paras:
            if p.startswith("# "):
                continue  # the title line itself
            if len(p) < 120:  # a heading or a one-liner: keep it with the next paragraph
                carry += p + "\n"
                continue
            n += 1
            chunks.append(Chunk(f"{path.name}#{n}", path.name, f"{title}\n{carry}{p}"))
            carry = ""
        if carry:
            n += 1
            chunks.append(Chunk(f"{path.name}#{n}", path.name, f"{title}\n{carry.strip()}"))
    return chunks


class BowEmbedder:
    """Offline stand-in for tests: hashed bag of words. Crude but deterministic."""

    name = "bow"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 1024), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 1024] += 1
        n = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(n == 0, 1, n)


class FastEmbedder:
    """BAAI/bge-small-en-v1.5 via fastembed: a small, good, local embedding model."""

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5"):
        from fastembed import TextEmbedding
        self.name = model
        self.model = TextEmbedding(model)

    def embed(self, texts: list[str]) -> np.ndarray:
        v = np.array(list(self.model.embed(texts)), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def get_embedder():
    return BowEmbedder() if os.environ.get("GRAPHY_EMBEDDER") == "bow" else FastEmbedder()


class VectorIndex:
    def __init__(self, chunks: list[Chunk], embedder):
        self.chunks = chunks
        self.embedder = embedder
        self.matrix = embedder.embed([c.text for c in chunks])

    def search(self, question: str, k: int = 4) -> list[tuple[Chunk, float]]:
        q = self.embedder.embed([question])[0]
        scores = self.matrix @ q
        order = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in order]


def rag_context(index: VectorIndex, question: str, k: int = 4) -> str:
    return "\n\n".join(f"[{c.id}]\n{c.text}" for c, _ in index.search(question, k))
