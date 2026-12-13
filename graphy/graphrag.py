"""GraphRAG: retrieve from the knowledge graph instead of (or as well as) from text.

Local search  - for questions about specific things: find the entities the
                question names, walk the graph around them, hand the model the
                facts it found (with sources), plus the paths that join them.
Global search - for "what are the main themes/risks?" questions that no single
                passage answers: cluster the graph into communities, summarise
                each once, then map the question over the summaries and reduce.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import networkx as nx

from .kg import Fact, KnowledgeGraph
from .llm import LLM


# --- entity linking ----------------------------------------------------------
def link_entities(question: str, kg: KnowledgeGraph) -> list[str]:
    """Entities whose name or alias appears in the question, longest match first."""
    names = sorted(((n, e.id) for e in kg.entities.values() for n in [e.name, *e.aliases]),
                   key=lambda x: -len(x[0]))
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, str]] = []
    for name, eid in names:
        for m in re.finditer(rf"(?<!\w){re.escape(name)}(?:e?s)?(?!\w)", question, re.IGNORECASE):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            if eid not in (x for _, x in found):
                found.append((m.start(), eid))
    return [eid for _, eid in sorted(found)]


# --- local search ------------------------------------------------------------
@dataclass
class GraphContext:
    seeds: list[str]
    facts: list[tuple[int, Fact]] = field(default_factory=list)  # (hop, fact)

    def text(self, kg: KnowledgeGraph) -> str:
        if not self.seeds:
            return "(no known entities found in the question)"
        lines = ["Entities in the question: "
                 + ", ".join(f"{kg.name(s)} ({kg.entities[s].type})" for s in self.seeds),
                 "Facts from the knowledge graph:"]
        for _, f in self.facts:
            lines.append(f"- {describe(kg, f)}")
        return "\n".join(lines)


def sources_of(kg: KnowledgeGraph, f: Fact) -> list[str]:
    """The documents a fact rests on, following inferred facts down to stated ones."""
    if not f.inferred:
        return [f.source] if f.source else []
    out: list[str] = []
    for k in f.because:
        for s in sources_of(kg, kg.facts[(k[0], k[1], k[2])]):
            if s not in out:
                out.append(s)
    return out


def describe(kg: KnowledgeGraph, f: Fact) -> str:
    s, o = kg.entities[f.s], kg.entities[f.o]
    how = f" (derived by rule '{f.rule}')" if f.inferred else ""
    return (f"{s.name} ({s.type}) {f.r} {o.name} ({o.type}){how} "
            f"[{', '.join(sources_of(kg, f))}]")


def local_search(question: str, kg: KnowledgeGraph, hops: int = 2,
                 max_facts: int = 40, hub_degree: int = 20) -> GraphContext:
    seeds = link_entities(question, kg)
    ctx = GraphContext(seeds)
    if not seeds:
        return ctx
    by_node: dict[str, list[Fact]] = {}
    for f in kg.facts.values():
        by_node.setdefault(f.s, []).append(f)
        by_node.setdefault(f.o, []).append(f)

    picked: dict[tuple, tuple[int, Fact]] = {}
    # 1. paths that join the question's entities come first: they are the "hops"
    for i, a in enumerate(seeds):
        for b in seeds[i + 1:]:
            try:
                for f in kg.path(a, b):
                    picked.setdefault(f.key, (0, f))
            except nx.NetworkXNoPath:
                pass
    # 2. then the neighbourhood, nearest first; busy hubs are not walked through
    frontier, seen = set(seeds), set(seeds)
    for hop in range(1, hops + 1):
        nxt = set()
        for node in frontier:
            if hop > 1 and len(by_node.get(node, [])) > hub_degree:
                continue
            for f in by_node.get(node, []):
                picked.setdefault(f.key, (hop, f))
                other = f.o if f.s == node else f.s
                if other not in seen:
                    nxt.add(other)
        seen |= nxt
        frontier = nxt
    # within a hop, derived facts first: they are the shortcuts rules made for us
    ranked = sorted(picked.values(), key=lambda hf: (hf[0], not hf[1].inferred, hf[1].r))
    ctx.facts = ranked[:max_facts]
    return ctx


# --- global search -----------------------------------------------------------
@dataclass
class Community:
    id: int
    members: list[str]
    facts: list[Fact]
    summary: str = ""


def communities(kg: KnowledgeGraph, seed: int = 7) -> list[Community]:
    """Groups of densely connected entities (Louvain), from stated facts only.

    Categories and broad places are left out: they connect everything to
    everything and would merge all communities into one.
    """
    skip = {e.id for e in kg.entities.values() if e.type in ("Category", "Country", "County")}
    g = nx.Graph()
    stated = [f for f in kg.facts.values() if not f.inferred and f.s not in skip and f.o not in skip]
    for f in stated:
        g.add_edge(f.s, f.o)
    groups = nx.community.louvain_communities(g, seed=seed)
    out = []
    for i, members in enumerate(sorted(groups, key=lambda m: (-len(m), sorted(m)))):
        facts = [f for f in stated if f.s in members and f.o in members]
        out.append(Community(i, sorted(members), facts))
    return out


def template_summary(kg: KnowledgeGraph, c: Community) -> str:
    """Offline summary: the facts themselves. Used in tests and with --no-llm."""
    names = ", ".join(kg.name(m) for m in c.members)
    facts = "; ".join(kg.sentence(f) for f in c.facts)
    return f"Community {c.id}: {names}. Facts: {facts}."


def summarize(kg: KnowledgeGraph, comms: list[Community], llm: LLM | None) -> None:
    for c in comms:
        if llm is None:
            c.summary = template_summary(kg, c)
            continue
        facts = "\n".join(f"- {describe(kg, f)}" for f in c.facts)
        c.summary = llm.complete(
            "Write a short report on this group of related things from Quillon Coffee Co.'s "
            "knowledge graph. Start with a one-line title. Then 3-5 sentences: what the group "
            "is, how its members connect, and any risks or incidents. Name every entity "
            f"involved in an incident. Use only these facts:\n{facts}",
            system="You write concise, factual summaries.",
        ).strip()


def global_answer(question: str, comms: list[Community], llm: LLM) -> tuple[str, list[dict]]:
    """Map: each community report answers what it can, with a 0-100 helpfulness score.
    Reduce: the helpful partial answers are combined into one answer."""
    partials = []
    for c in comms:
        raw = llm.complete(
            f"Question: {question}\n\nReport:\n{c.summary}\n\n"
            'Using only the report, list the points that help answer the question. Reply as JSON: '
            '{"points": ["..."], "score": <0-100, how much this report helps>}',
            system="You reply with JSON only.", json_mode=True)
        try:
            d = json.loads(raw)
            partials.append({"community": c.id, "score": int(d.get("score", 0)),
                             "points": [str(p) for p in d.get("points", [])]})
        except (json.JSONDecodeError, ValueError, TypeError):
            continue
    useful = sorted((p for p in partials if p["score"] > 0 and p["points"]),
                    key=lambda p: -p["score"])
    if not useful:
        return "The knowledge graph doesn't contain an answer to that.", partials
    notes = "\n".join(f"- {pt}" for p in useful for pt in p["points"])
    text = llm.complete(
        f"Question: {question}\n\nNotes gathered from community reports, most useful first:\n"
        f"{notes}\n\nWrite the answer using only these notes.",
        system="You answer clearly and only from the notes given.")
    return text.strip(), partials


def evidence(answer_text: str, ctx: GraphContext, kg: KnowledgeGraph) -> list[str]:
    """For each thing the answer names, the chain of context facts that links it to
    the question's entities: the citation comes from the graph, not from the model."""
    named = [e.id for e in kg.entities.values()
             if e.type != "Category" and e.id not in ctx.seeds and e.name.lower() in answer_text.lower()]
    g = nx.Graph()
    for _, f in ctx.facts:
        g.add_edge(f.s, f.o, fact=f)
    out: list[str] = []
    for target in named:
        best = None
        for seed in ctx.seeds:
            if seed in g and target in g and nx.has_path(g, seed, target):
                p = nx.shortest_path(g, seed, target)
                if best is None or len(p) < len(best):
                    best = p
        for a, b in zip(best or [], (best or [])[1:]):
            line = describe(kg, g.edges[a, b]["fact"])
            if line not in out:
                out.append(line)
    return out


# --- answering ---------------------------------------------------------------
ANSWER_SYSTEM = ("You answer questions about Quillon Coffee Co. using only the context given. "
                 "If the context does not contain the answer, say you don't know. "
                 "Cite the source documents in square brackets. "
                 "End with one final line starting 'Answer:' that gives only the answer itself "
                 "(for a list, the items separated by commas).")


def answer(question: str, context: str, llm: LLM) -> str:
    return llm.complete(f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:",
                        system=ANSWER_SYSTEM).strip()
