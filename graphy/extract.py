"""Building the graph from text with an LLM, guided and checked by the ontology.

Three steps, each one a lesson on its own:
1. extract   - the model reads a document and lists entities and facts, using
               ONLY the classes and relations the ontology defines
2. validate  - every fact is checked against the ontology; off-schema facts are
               rejected with a reason instead of silently polluting the graph
3. resolve   - names that mean the same thing ("Huila Washed Caturra lot",
               "Huila Washed Caturra") are merged into one entity
"""
from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .kg import KnowledgeGraph, norm
from .llm import LLM
from .ontology import Ontology
from .taxonomy import Taxonomy

SYSTEM = "You turn business documents into a knowledge graph. You reply with JSON only."


def build_prompt(doc_text: str, onto: Ontology, taxonomy: Taxonomy) -> str:
    classes = "\n".join(
        f"- {c}" + (f" (a kind of {s['parent']})" if s.get("parent") else "")
        + (f": {s['comment']}" if s.get("comment") else "")
        for c, s in onto.classes.items() if c != "Category"
    )
    rels = "\n".join(f"- {r.name}: {'/'.join(r.domain)} -> {'/'.join(r.range)}"
                     for r in onto.relations.values() if r.name != "broader")
    cats = ", ".join(c.label for c in taxonomy.concepts.values() if not c.children)
    return f"""Read the document and list the entities and facts it states.

Entity types (use the most specific one that fits):
{classes}

Relations (subject type -> object type):
{rels}

For inCategory, the object must be one of these product categories: {cats}.

Rules:
- Use names exactly as the document writes them. Do not invent facts.
- Only use the types and relations listed above.
- A product made from another product "uses" it.

Reply as JSON:
{{"entities": [{{"name": "...", "type": "..."}}],
 "facts": [{{"subject": "...", "relation": "...", "object": "..."}}]}}

Document:
\"\"\"
{doc_text}
\"\"\""""


def glean_prompt(first: dict, onto: Ontology) -> str:
    """Self-reflection round (Edge et al., 2024): show the model its own output and
    ask only for what it missed, relation by relation."""
    rels = ", ".join(r for r in onto.relations if r != "broader")
    return f"""Here is what you extracted from the document so far:
{json.dumps(first, indent=1)}

MANY facts were missed in the last extraction. Read the document again and go through
each relation in turn ({rels}). List ONLY facts that are stated in the document and
missing above, plus any new entities they need. Use the same JSON shape. Reply with
{{"entities": [], "facts": []}} if nothing was missed."""


@dataclass
class ExtractionReport:
    kept: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    merged: list[str] = field(default_factory=list)
    repaired: list[str] = field(default_factory=list)


def _same_entity(a: str, b: str) -> bool:
    na, nb = norm(a), norm(b)
    if na == nb:
        return True
    short, long_ = sorted((na, nb), key=len)
    if len(short.split()) >= 2 and (long_.startswith(short + " ") or long_.endswith(" " + short)):
        return True  # "huila washed caturra" vs "huila washed caturra lot" / "incident inc 2026 11"
    return difflib.SequenceMatcher(None, na, nb).ratio() >= 0.92


def _fuzzy(kg: KnowledgeGraph, name: str) -> str | None:
    """Loose name match, never onto a taxonomy category ("Quillon Cold Brew" is not "Cold Brew")."""
    return next((e.id for e in kg.entities.values()
                 if e.type != "Category" and _same_entity(e.name, name)), None)


def merge_into(kg: KnowledgeGraph, name: str, type_: str, onto: Ontology,
               report: ExtractionReport) -> str:
    """Add an entity, reusing an existing one that is the same thing."""
    for e in kg.entities.values():
        compatible = onto.is_subclass(type_, e.type) or onto.is_subclass(e.type, type_)
        if compatible and _same_entity(e.name, name):  # never merge across unrelated types
            if norm(e.name) != norm(name):
                report.merged.append(f"'{name}' -> '{e.name}'")
                if name not in e.aliases:
                    e.aliases.append(name)
            if type_ != e.type and onto.is_subclass(type_, e.type):
                e.type = type_  # a more specific type wins
            return e.id
    return kg.add_entity(name, type_)


def apply_extraction(kg: KnowledgeGraph, raw: dict, source: str, onto: Ontology,
                     report: ExtractionReport, repair: bool = True) -> None:
    """Add one document's extraction to the graph, checking every fact.

    With repair=True the ontology also fixes two common model mistakes:
    - a fact written backwards ("Product sells Store") is flipped when only the
      reversed direction fits the domain and range
    - an object the model forgot to list as an entity is created when the
      relation's range names exactly one class (that is what the range says it is)
    """
    local: dict[str, str] = {}  # name as written in this doc -> entity id
    for ent in raw.get("entities", []):
        name, t = str(ent.get("name", "")).strip(), onto.class_name(str(ent.get("type", "")))
        if not name:
            continue
        if t is None or t == "Category":
            report.rejected.append(f"entity {name!r}: unknown type {ent.get('type')!r}")
            continue
        local[norm(name)] = merge_into(kg, name, t, onto, report)

    for f in raw.get("facts", []):
        s, r, o = (str(f.get(k, "")).strip() for k in ("subject", "relation", "object"))
        if r not in onto.relations:
            inv = next((x.name for x in onto.relations.values() if x.inverse == r), None)
            if inv:
                s, r, o = o, inv, s  # "X suppliedBy Y" is stored as "Y supplies X"
            else:
                report.rejected.append(f"{s} {r} {o}: relation not in the ontology")
                continue
        if norm(s) in ("", "none", "null") or norm(o) in ("", "none", "null"):
            report.rejected.append(f"{s} {r} {o}: empty subject or object")
            continue
        sid = local.get(norm(s)) or kg.resolve(s) or _fuzzy(kg, s)
        oid = local.get(norm(o)) or kg.resolve(o) or _fuzzy(kg, o)
        rng = onto.relations[r].range
        if (repair and sid is not None and oid is None and len(rng) == 1
                and rng[0] != "Category"                       # categories come from the taxonomy only
                and onto.class_name(o) is None                 # "GreenCoffeeLot" is a class, not a thing
                and not onto.check(kg.entities[sid].type, r, rng[0])):  # the subject must fit the domain
            oid = local[norm(o)] = merge_into(kg, o, rng[0], onto, report)
            report.repaired.append(f"{s} {r} {o}: created '{o}' as {rng[0]} (from the range of {r})")
        if sid is None or oid is None:
            missing = s if sid is None else o
            report.rejected.append(f"{s} {r} {o}: '{missing}' was not listed as an entity")
            continue
        st, ot = kg.entities[sid].type, kg.entities[oid].type
        problems = onto.check(st, r, ot)
        if problems and repair and not onto.check(ot, r, st):
            sid, oid = oid, sid
            report.repaired.append(f"{s} {r} {o}: flipped to {o} {r} {s} (only that direction fits)")
            problems = []
        if problems:
            report.rejected.append(f"{s} {r} {o}: {problems[0]}")
            continue
        if kg.add_fact(sid, r, oid, source=source):
            report.kept.append(f"{kg.name(sid)} {r} {kg.name(oid)}")


def extract_graph(llm: LLM, docs_dir: str | Path, onto: Ontology, taxonomy: Taxonomy,
                  repair: bool = True, gleanings: int = 0) -> tuple[KnowledgeGraph, ExtractionReport]:
    kg = KnowledgeGraph()
    kg.add_taxonomy(taxonomy)
    report = ExtractionReport()
    for path in sorted(Path(docs_dir).glob("*.md")):
        prompt = build_prompt(path.read_text(), onto, taxonomy)
        reply = llm.complete(prompt, SYSTEM, json_mode=True)
        try:
            raw = json.loads(reply)
        except json.JSONDecodeError:
            report.rejected.append(f"{path.name}: reply was not JSON")
            continue
        apply_extraction(kg, raw, path.name, onto, report, repair)
        seen = raw
        for _ in range(gleanings):
            more_reply = llm.complete(prompt + "\n\n" + glean_prompt(seen, onto), SYSTEM, json_mode=True)
            try:
                more = json.loads(more_reply)
            except json.JSONDecodeError:
                break
            if not more.get("facts"):
                break
            apply_extraction(kg, more, path.name, onto, report, repair)
            seen = {"entities": seen.get("entities", []) + more.get("entities", []),
                    "facts": seen.get("facts", []) + more.get("facts", [])}
    return kg, report


def score(extracted: KnowledgeGraph, gold: KnowledgeGraph) -> dict:
    """Precision and recall of stated facts against the hand-checked gold graph."""
    def keys(kg: KnowledgeGraph, map_to: KnowledgeGraph) -> set:
        out = set()
        for f in kg.facts.values():
            if f.inferred or f.source == "taxonomy.yaml":
                continue
            # map each name to the gold entity it means, with the same matching
            # the extractor uses; otherwise "X lot" would count as wrong
            s = map_to.resolve(kg.name(f.s)) or _fuzzy(map_to, kg.name(f.s)) or kg.name(f.s)
            o = map_to.resolve(kg.name(f.o)) or _fuzzy(map_to, kg.name(f.o)) or kg.name(f.o)
            out.add((s, f.r, o))
        return out

    ext, ref = keys(extracted, gold), keys(gold, gold)
    hit = ext & ref
    p = len(hit) / len(ext) if ext else 0.0
    r = len(hit) / len(ref) if ref else 0.0
    return {"extracted": len(ext), "gold": len(ref), "correct": len(hit),
            "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
            "missed": sorted(ref - ext), "wrong": sorted(ext - ref)}
