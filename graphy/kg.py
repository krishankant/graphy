"""A knowledge graph: typed entities joined by facts (subject, relation, object).

Every fact remembers where it came from: a source document, or the rule that
derived it and the facts that rule used. That is what lets GraphRAG cite its
answers and explain its inferences.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import networkx as nx
import yaml

from .ontology import Ontology
from .taxonomy import Taxonomy


def norm(name: str) -> str:
    """Normalise a name for matching: lower case, no accents, single spaces."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    return re.sub(r"^the ", "", s)


@dataclass
class Entity:
    id: str
    name: str
    type: str
    aliases: list[str] = field(default_factory=list)


@dataclass
class Fact:
    s: str
    r: str
    o: str
    source: str | None = None           # document the fact was read from
    rule: str | None = None             # or the rule that derived it
    because: list[list[str]] = field(default_factory=list)  # facts the rule used

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.s, self.r, self.o)

    @property
    def inferred(self) -> bool:
        return self.rule is not None


class KnowledgeGraph:
    def __init__(self) -> None:
        self.entities: dict[str, Entity] = {}
        self.facts: dict[tuple[str, str, str], Fact] = {}

    # --- building ------------------------------------------------------------
    def add_entity(self, name: str, type: str, aliases: list[str] | tuple = ()) -> str:
        eid = norm(name).replace(" ", "-")
        if eid in self.entities:
            e = self.entities[eid]
            e.aliases += [a for a in aliases if a not in e.aliases]
        else:
            self.entities[eid] = Entity(eid, name, type, list(aliases))
        return eid

    def resolve(self, name: str) -> str | None:
        """Find an entity by name or alias."""
        n = norm(name)
        if n.replace(" ", "-") in self.entities:
            return n.replace(" ", "-")
        for e in self.entities.values():
            if any(norm(a) == n for a in e.aliases):
                return e.id
        return None

    def add_fact(self, s: str, r: str, o: str, source: str | None = None,
                 rule: str | None = None, because: list | None = None) -> Fact | None:
        """Add a fact between two existing entity ids. Returns it if new."""
        if (s, r, o) in self.facts:
            return None
        f = Fact(s, r, o, source, rule, [list(k) for k in (because or [])])
        self.facts[f.key] = f
        return f

    @classmethod
    def from_gold(cls, path: str | Path, taxonomy: Taxonomy | None = None) -> "KnowledgeGraph":
        d = yaml.safe_load(Path(path).read_text())
        kg = cls()
        if taxonomy:
            kg.add_taxonomy(taxonomy)
        for e in d["entities"]:
            kg.add_entity(e["name"], e["type"], e.get("aliases", []))
        for s, r, o, src in d["triples"]:
            sid, oid = kg.resolve(s), kg.resolve(o)
            if sid is None or oid is None:
                raise ValueError(f"gold triple names an unknown entity: {s} / {o}")
            kg.add_fact(sid, r, oid, source=src)
        return kg

    def add_taxonomy(self, taxonomy: Taxonomy) -> None:
        """Each taxonomy concept becomes a Category entity linked by `broader`."""
        ids = {c.id: self.add_entity(c.label, "Category", c.alt)
               for c in taxonomy.concepts.values()}
        for c in taxonomy.concepts.values():
            if c.parent:
                self.add_fact(ids[c.id], "broader", ids[c.parent], source="taxonomy.yaml")

    # --- checking and reasoning ----------------------------------------------
    def validate(self, onto: Ontology) -> list[str]:
        problems = []
        for e in self.entities.values():
            if e.type not in onto.classes:
                problems.append(f"{e.name}: unknown class {e.type}")
        for f in self.facts.values():
            st, ot = self.entities[f.s].type, self.entities[f.o].type
            if st in onto.classes and ot in onto.classes:
                for p in onto.check(st, f.r, ot):
                    problems.append(f"{self.sentence(f)}: {p}")
        return problems

    def infer(self, onto: Ontology) -> list[Fact]:
        """Apply transitivity and the ontology's rules until nothing new appears."""
        new: list[Fact] = []
        while True:
            added = []
            for rel in onto.relations.values():
                if rel.transitive:
                    added += self._transitive(rel.name)
            for rule in onto.rules:
                added += self._apply(rule)
            if not added:
                return new
            new += added

    def _transitive(self, rel: str) -> list[Fact]:
        by_s: dict[str, list[str]] = {}
        for s, r, o in list(self.facts):
            if r == rel:
                by_s.setdefault(s, []).append(o)
        out = []
        for a, bs in by_s.items():
            for b in bs:
                for c in by_s.get(b, []):
                    if a != c:
                        f = self.add_fact(a, rel, c, rule=f"transitive {rel}",
                                          because=[(a, rel, b), (b, rel, c)])
                        if f:
                            out.append(f)
        return out

    def _apply(self, rule) -> list[Fact]:
        bindings: list[tuple[dict, list]] = [({}, [])]
        for s, r, o in rule.body:
            nxt = []
            for env, used in bindings:
                for key in list(self.facts):
                    fs, fr, fo = key
                    if fr != r:
                        continue
                    e2 = dict(env)
                    if not _bind(e2, s, fs) or not _bind(e2, o, fo):
                        continue
                    nxt.append((e2, used + [key]))
            bindings = nxt
        out = []
        hs, hr, ho = rule.head
        for env, used in bindings:
            s, o = env.get(hs, hs), env.get(ho, ho)
            if s != o:
                f = self.add_fact(s, hr, o, rule=rule.name, because=used)
                if f:
                    out.append(f)
        return out

    def explain(self, key: tuple[str, str, str], depth: int = 0) -> list[str]:
        """A proof tree for a fact: where it came from, all the way down."""
        f = self.facts[key]
        pad = "  " * depth
        if not f.inferred:
            return [f"{pad}{self.sentence(f)}  [{f.source}]"]
        lines = [f"{pad}{self.sentence(f)}  (rule: {f.rule})"]
        for k in f.because:
            lines += self.explain((k[0], k[1], k[2]), depth + 1)
        return lines

    # --- reading -------------------------------------------------------------
    def name(self, eid: str) -> str:
        return self.entities[eid].name

    def sentence(self, f: Fact) -> str:
        return f"{self.name(f.s)} {f.r} {self.name(f.o)}"

    def about(self, eid: str) -> list[Fact]:
        return [f for f in self.facts.values() if eid in (f.s, f.o)]

    def to_networkx(self, include_inferred: bool = True) -> nx.MultiDiGraph:
        g = nx.MultiDiGraph()
        for e in self.entities.values():
            g.add_node(e.id, name=e.name, type=e.type)
        for f in self.facts.values():
            if include_inferred or not f.inferred:
                g.add_edge(f.s, f.o, key=f.r, relation=f.r)
        return g

    def path(self, a: str, b: str) -> list[Fact]:
        """Shortest chain of stated facts linking two entities, in either direction."""
        g = self.to_networkx(include_inferred=False).to_undirected(as_view=True)
        nodes = nx.shortest_path(g, a, b)
        out = []
        for x, y in zip(nodes, nodes[1:]):
            f = next((f for f in self.facts.values() if not f.inferred
                      and {f.s, f.o} == {x, y}), None)
            out.append(f)
        return out

    def stats(self) -> dict:
        inferred = sum(f.inferred for f in self.facts.values())
        return {"entities": len(self.entities), "facts": len(self.facts),
                "stated": len(self.facts) - inferred, "inferred": inferred}

    # --- saving --------------------------------------------------------------
    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({
            "entities": [asdict(e) for e in self.entities.values()],
            "facts": [asdict(f) for f in self.facts.values()],
        }, indent=1))

    @classmethod
    def load(cls, path: str | Path) -> "KnowledgeGraph":
        d = json.loads(Path(path).read_text())
        kg = cls()
        for e in d["entities"]:
            kg.entities[e["id"]] = Entity(**e)
        for f in d["facts"]:
            fact = Fact(**f)
            kg.facts[fact.key] = fact
        return kg


def _bind(env: dict, term: str, value: str) -> bool:
    if not term.startswith("?"):
        return term == value
    if term in env:
        return env[term] == value
    env[term] = value
    return True
