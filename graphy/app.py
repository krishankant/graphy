"""Wiring: load the taxonomy, ontology, graph and baseline index in one place."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import yaml

from . import graphrag
from .kg import KnowledgeGraph
from .llm import LLM
from .ontology import Ontology
from .rag import VectorIndex, get_embedder, load_chunks, rag_context
from .taxonomy import Taxonomy

DATA = Path(os.environ.get("GRAPHY_DATA", Path(__file__).resolve().parent.parent / "data"))
VAR = Path(os.environ.get("GRAPHY_VAR", "var"))


@dataclass
class App:
    data: Path = DATA
    var: Path = VAR

    @cached_property
    def taxonomy(self) -> Taxonomy:
        return Taxonomy.load(self.data / "taxonomy.yaml")

    @cached_property
    def ontology(self) -> Ontology:
        return Ontology.load(self.data / "ontology.yaml")

    @cached_property
    def graph(self) -> KnowledgeGraph:
        """The built graph if `graphy build` has run, else the gold graph plus inference."""
        built = self.var / "graph.json"
        if built.exists():
            return KnowledgeGraph.load(built)
        return self.build_gold()

    def build_gold(self) -> KnowledgeGraph:
        kg = KnowledgeGraph.from_gold(self.data / "gold.yaml", self.taxonomy)
        kg.infer(self.ontology)
        return kg

    @cached_property
    def index(self) -> VectorIndex:
        return VectorIndex(load_chunks(self.data / "docs"), get_embedder())

    def questions(self) -> list[dict]:
        return yaml.safe_load((self.data / "questions.yaml").read_text())

    def context(self, question: str, mode: str, k: int = 4) -> str:
        if mode == "rag":
            return rag_context(self.index, question, k)
        if mode == "graph":
            return graphrag.local_search(question, self.graph).text(self.graph)
        if mode == "hybrid":  # graph facts first, then the best text chunks
            return self.context(question, "graph") + "\n\nText passages:\n" + rag_context(self.index, question, k)
        raise ValueError(f"unknown mode {mode}")

    def communities(self, llm: LLM | None) -> list[graphrag.Community]:
        comms = graphrag.communities(self.graph)
        graphrag.summarize(self.graph, comms, llm)
        return comms

    def ask(self, question: str, mode: str, llm: LLM, k: int = 4) -> tuple[str, str]:
        """Returns (answer, context used)."""
        if mode == "global":
            comms = self.communities(llm)
            text, partials = graphrag.global_answer(question, comms, llm)
            used = "\n\n".join(c.summary for c in comms
                               if any(p["community"] == c.id and p["score"] > 0 for p in partials))
            return text, used
        ctx = self.context(question, mode, k)
        return graphrag.answer(question, ctx, llm), ctx
