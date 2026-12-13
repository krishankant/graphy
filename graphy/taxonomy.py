"""A taxonomy: one tree of categories, each with a preferred label and synonyms.

The shape follows W3C SKOS (prefLabel, altLabel, broader, narrower), so the
tree can be exported to the standard format with `to_skos()`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import SKOS

QUILLON = Namespace("https://example.org/quillon/")


@dataclass
class Concept:
    id: str
    label: str
    alt: list[str] = field(default_factory=list)
    parent: str | None = None
    children: list[str] = field(default_factory=list)


class Taxonomy:
    def __init__(self, name: str, concepts: dict[str, Concept], root: str):
        self.name = name
        self.concepts = concepts
        self.root = root

    @classmethod
    def load(cls, path: str | Path) -> "Taxonomy":
        data = yaml.safe_load(Path(path).read_text())
        concepts: dict[str, Concept] = {}

        def walk(node: dict, parent: str | None) -> None:
            c = Concept(node["id"], node["label"], list(node.get("alt", [])), parent)
            if c.id in concepts:
                raise ValueError(f"duplicate concept id {c.id!r}")
            concepts[c.id] = c
            for child in node.get("children", []):
                c.children.append(child["id"])
                walk(child, c.id)

        walk(data["root"], None)
        return cls(data.get("name", "taxonomy"), concepts, data["root"]["id"])

    # --- lookups -------------------------------------------------------------
    def get(self, key: str) -> Concept:
        """Find a concept by id, preferred label or alternative label."""
        k = key.strip().lower()
        for c in self.concepts.values():
            if k == c.id or k == c.label.lower() or k in (a.lower() for a in c.alt):
                return c
        raise KeyError(key)

    def ancestors(self, cid: str) -> list[Concept]:
        """Parent, grandparent, ... up to the root."""
        out, cur = [], self.concepts[cid].parent
        while cur:
            out.append(self.concepts[cur])
            cur = self.concepts[cur].parent
        return out

    def descendants(self, cid: str) -> list[Concept]:
        out: list[Concept] = []
        for child in self.concepts[cid].children:
            out.append(self.concepts[child])
            out.extend(self.descendants(child))
        return out

    def is_a(self, cid: str, ancestor: str) -> bool:
        """True when `cid` is `ancestor` or sits anywhere below it."""
        return cid == ancestor or any(a.id == ancestor for a in self.ancestors(cid))

    def path(self, cid: str) -> str:
        chain = [self.concepts[cid]] + self.ancestors(cid)
        return " > ".join(c.label for c in reversed(chain))

    def find_mentions(self, text: str) -> list[Concept]:
        """Concepts whose label or synonym appears in `text` (whole words, longest first)."""
        found: list[tuple[int, Concept]] = []
        taken: list[tuple[int, int]] = []
        names = sorted(
            ((n, c) for c in self.concepts.values() for n in [c.label, *c.alt]),
            key=lambda nc: -len(nc[0]),
        )
        for name, c in names:
            for m in re.finditer(rf"(?<!\w){re.escape(name)}(?:e?s)?(?!\w)", text, re.IGNORECASE):
                if any(m.start() < e and s < m.end() for s, e in taken):
                    continue  # this span is already part of a longer match
                taken.append((m.start(), m.end()))
                if all(c.id != f.id for _, f in found):
                    found.append((m.start(), c))
        return [c for _, c in sorted(found, key=lambda x: x[0])]

    # --- output --------------------------------------------------------------
    def render(self, cid: str | None = None, prefix: str = "") -> str:
        cid = cid or self.root
        c = self.concepts[cid]
        alt = f"  (also: {', '.join(c.alt)})" if c.alt else ""
        lines = [f"{c.label}{alt}"]
        for i, child in enumerate(c.children):
            last = i == len(c.children) - 1
            sub = self.render(child, "").splitlines()
            lines.append(("└── " if last else "├── ") + sub[0])
            lines.extend(("    " if last else "│   ") + s for s in sub[1:])
        return "\n".join(prefix + line for line in lines)

    def to_skos(self) -> Graph:
        g = Graph()
        g.bind("skos", SKOS)
        g.bind("q", QUILLON)
        scheme = URIRef(QUILLON["product-taxonomy"])
        g.add((scheme, RDF.type, SKOS.ConceptScheme))
        g.add((scheme, SKOS.prefLabel, Literal(self.name, lang="en")))
        for c in self.concepts.values():
            u = URIRef(QUILLON[c.id])
            g.add((u, RDF.type, SKOS.Concept))
            g.add((u, SKOS.inScheme, scheme))
            g.add((u, SKOS.prefLabel, Literal(c.label, lang="en")))
            for a in c.alt:
                g.add((u, SKOS.altLabel, Literal(a, lang="en")))
            if c.parent:
                g.add((u, SKOS.broader, URIRef(QUILLON[c.parent])))
                g.add((URIRef(QUILLON[c.parent]), SKOS.narrower, u))
            else:
                g.add((scheme, SKOS.hasTopConcept, u))
        return g
