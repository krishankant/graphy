"""An ontology: the kinds of things that exist, how they may connect, and rules.

- classes form an is-a hierarchy (CoffeeFarm is a Supplier is an Organization)
- relations have a domain (allowed subject classes) and a range (allowed object
  classes), and may be transitive or have a named inverse
- rules derive new facts from existing ones (a tiny Datalog / SWRL)

`to_owl()` writes the same thing as W3C OWL 2 in Turtle, so tools such as
Protégé can open it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection

Q = Namespace("https://example.org/quillon/onto#")


@dataclass
class Relation:
    name: str
    domain: list[str]
    range: list[str]
    inverse: str | None = None
    transitive: bool = False


@dataclass
class Rule:
    name: str
    explain: str
    body: list[tuple[str, str, str]]  # the "if" atoms
    head: tuple[str, str, str]        # the "then" atom


@dataclass
class Ontology:
    name: str
    classes: dict[str, dict] = field(default_factory=dict)
    relations: dict[str, Relation] = field(default_factory=dict)
    rules: list[Rule] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "Ontology":
        d = yaml.safe_load(Path(path).read_text())
        onto = cls(d.get("name", "ontology"))
        for name, spec in d["classes"].items():
            onto.classes[name] = spec or {}
        for name, spec in d["relations"].items():
            onto.relations[name] = Relation(
                name, list(spec["domain"]), list(spec["range"]),
                spec.get("inverse"), bool(spec.get("transitive", False)),
            )
        for r in d.get("rules", []):
            onto.rules.append(Rule(r["name"], r.get("explain", ""),
                                   [tuple(a) for a in r["if"]], tuple(r["then"])))
        onto._check_self()
        return onto

    def _check_self(self) -> None:
        for name, spec in self.classes.items():
            p = spec.get("parent")
            if p and p not in self.classes:
                raise ValueError(f"class {name} has unknown parent {p}")
        for r in self.relations.values():
            for c in r.domain + r.range:
                if c not in self.classes:
                    raise ValueError(f"relation {r.name} mentions unknown class {c}")
        for rule in self.rules:
            for _, rel, _ in [*rule.body, rule.head]:
                if rel not in self.relations:
                    raise ValueError(f"rule {rule.name} uses unknown relation {rel}")

    # --- class hierarchy -----------------------------------------------------
    def superclasses(self, cls: str) -> list[str]:
        """The class itself, then its parent, grandparent, ..."""
        out: list[str] = []
        cur: str | None = cls
        while cur:
            out.append(cur)
            cur = self.classes[cur].get("parent")
        return out

    def is_subclass(self, cls: str, of: str) -> bool:
        return of in self.superclasses(cls)

    def class_name(self, raw: str) -> str | None:
        """Map a loosely written class name ('coffee farm') to the real one."""
        key = raw.replace(" ", "").replace("_", "").replace("-", "").lower()
        for c in self.classes:
            if c.lower() == key:
                return c
        return None

    def inverse_name(self, rel: str) -> str:
        r = self.relations.get(rel)
        return r.inverse if r and r.inverse else f"inverse of {rel}"

    # --- validation ----------------------------------------------------------
    def check(self, subj_type: str, rel: str, obj_type: str) -> list[str]:
        """Problems with the fact (subject of subj_type) -rel-> (object of obj_type)."""
        r = self.relations.get(rel)
        if r is None:
            return [f"unknown relation '{rel}'"]
        problems = []
        if not any(self.is_subclass(subj_type, d) for d in r.domain):
            problems.append(f"'{rel}' needs a subject of type {'/'.join(r.domain)}, got {subj_type}")
        if not any(self.is_subclass(obj_type, c) for c in r.range):
            problems.append(f"'{rel}' needs an object of type {'/'.join(r.range)}, got {obj_type}")
        return problems

    # --- export --------------------------------------------------------------
    def to_owl(self) -> Graph:
        g = Graph()
        g.bind("q", Q)
        g.bind("owl", OWL)
        onto = URIRef(str(Q).rstrip("#"))
        g.add((onto, RDF.type, OWL.Ontology))
        g.add((onto, RDFS.label, Literal(self.name)))

        def class_or_union(names: list[str]):
            if len(names) == 1:
                return Q[names[0]]
            node, lst = BNode(), BNode()
            Collection(g, lst, [Q[n] for n in names])
            g.add((node, RDF.type, OWL.Class))
            g.add((node, OWL.unionOf, lst))
            return node

        for name, spec in self.classes.items():
            g.add((Q[name], RDF.type, OWL.Class))
            if spec.get("parent"):
                g.add((Q[name], RDFS.subClassOf, Q[spec["parent"]]))
            if spec.get("comment"):
                g.add((Q[name], RDFS.comment, Literal(spec["comment"])))
        for r in self.relations.values():
            g.add((Q[r.name], RDF.type, OWL.ObjectProperty))
            g.add((Q[r.name], RDFS.domain, class_or_union(r.domain)))
            g.add((Q[r.name], RDFS.range, class_or_union(r.range)))
            if r.transitive:
                g.add((Q[r.name], RDF.type, OWL.TransitiveProperty))
            if r.inverse:
                g.add((Q[r.inverse], RDF.type, OWL.ObjectProperty))
                g.add((Q[r.inverse], OWL.inverseOf, Q[r.name]))
        for rule in self.rules:
            chain = self.rule_as_chain(rule)
            if chain:  # OWL 2 can say it natively: r1 ∘ r2 ⊑ head
                lst = BNode()
                Collection(g, lst, [Q[p] for p in chain])
                g.add((Q[rule.head[1]], OWL.propertyChainAxiom, lst))
        return g

    def rule_as_chain(self, rule: Rule) -> list[str] | None:
        """Express a rule as an OWL property chain, if its shape allows.

        e.g. affects(?i,?x) & uses(?p,?x) -> affects(?i,?p)
        walks ?i -affects-> ?x -usedIn-> ?p, so it is the chain [affects, usedIn].
        """
        start, _, end = rule.head
        atoms, cur, chain = list(rule.body), start, []
        while atoms:
            for a in atoms:
                s, rel, o = a
                if s == cur:
                    chain.append(rel); cur = o
                elif o == cur and self.relations[rel].inverse:
                    chain.append(self.relations[rel].inverse); cur = s
                else:
                    continue
                atoms.remove(a)
                break
            else:
                return None
        return chain if cur == end else None
