"""graphy command line. Run `graphy -h` for the list of commands."""
from __future__ import annotations

import argparse
import json
import sys

from . import graphrag
from .app import App
from .evaluate import Row, context_recall, is_correct, summarise
from .kg import KnowledgeGraph


def _llm(args):
    from .llm import OllamaLLM
    return OllamaLLM(getattr(args, "model", None))


def cmd_taxonomy(app: App, args) -> None:
    t = app.taxonomy
    if args.action == "show":
        print(t.render())
    elif args.action == "find":
        for c in t.find_mentions(args.text):
            print(f"{c.label:22} {t.path(c.id)}")
    elif args.action == "export":
        print(t.to_skos().serialize(format="turtle"))


def cmd_ontology(app: App, args) -> None:
    o = app.ontology
    if args.action == "show":
        print("Classes (is-a):")
        for c in o.classes:
            print(f"  {' > '.join(reversed(o.superclasses(c)))}")
        print("Relations:")
        for r in o.relations.values():
            extra = (" [transitive]" if r.transitive else "") + (f" inverse: {r.inverse}" if r.inverse else "")
            print(f"  {r.name}: {'/'.join(r.domain)} -> {'/'.join(r.range)}{extra}")
        print("Rules:")
        for r in o.rules:
            print(f"  {r.name}: {r.explain}")
    elif args.action == "check":
        kg = KnowledgeGraph.from_gold(app.data / "gold.yaml", app.taxonomy)
        problems = kg.validate(o)
        print("\n".join(problems) or f"OK: all {len(kg.facts)} facts fit the ontology")
    elif args.action == "export":
        print(o.to_owl().serialize(format="turtle"))


def cmd_build(app: App, args) -> None:
    if args.source == "gold":
        kg = KnowledgeGraph.from_gold(app.data / "gold.yaml", app.taxonomy)
    else:
        kg = KnowledgeGraph.load(app.var / "extracted.json")
    before = kg.stats()
    new = kg.infer(app.ontology)
    kg.save(app.var / "graph.json")
    print(f"stated facts: {before['facts']}, inferred: {len(new)}, entities: {len(kg.entities)}")
    by_rule: dict[str, int] = {}
    for f in new:
        by_rule[f.rule] = by_rule.get(f.rule, 0) + 1
    for rule, n in sorted(by_rule.items(), key=lambda x: -x[1]):
        print(f"  {n:3} from {rule}")
    print(f"saved {app.var / 'graph.json'}")


def _entity(app: App, name: str) -> str:
    eid = app.graph.resolve(name)
    if eid is None:
        sys.exit(f"no entity called {name!r}")
    return eid


def cmd_facts(app: App, args) -> None:
    kg = app.graph
    eid = _entity(app, args.name)
    e = kg.entities[eid]
    print(f"{e.name} ({' > '.join(reversed(app.ontology.superclasses(e.type)))})")
    for f in sorted(kg.about(eid), key=lambda f: (f.inferred, f.r)):
        print(f"  {'*' if f.inferred else ' '} {kg.sentence(f)}")
    print("  (* = inferred)")


def cmd_path(app: App, args) -> None:
    kg = app.graph
    for f in kg.path(_entity(app, args.a), _entity(app, args.b)):
        print(f"  {kg.sentence(f)}  [{f.source}]")


def cmd_why(app: App, args) -> None:
    kg = app.graph
    key = (_entity(app, args.subject), args.relation, _entity(app, args.object))
    if key not in kg.facts:
        sys.exit("the graph does not contain that fact")
    print("\n".join(kg.explain(key)))


def cmd_extract(app: App, args) -> None:
    from .extract import extract_graph, score
    llm = _llm(args)
    kg, report = extract_graph(llm, app.data / "docs", app.ontology, app.taxonomy,
                               repair=not args.strict, gleanings=args.gleanings)
    kg.save(app.var / "extracted.json")
    s = score(kg, app.build_gold())
    print(f"model: {llm.name}")
    print(f"kept {len(report.kept)} facts, rejected {len(report.rejected)}, "
          f"repaired {len(report.repaired)}, merged {len(report.merged)} names")
    for line in report.repaired[: args.show]:
        print(f"  repaired: {line}")
    for line in report.rejected[: args.show]:
        print(f"  rejected: {line}")
    for line in report.merged[: args.show]:
        print(f"  merged:   {line}")
    print(f"vs gold: precision {s['precision']}, recall {s['recall']}, f1 {s['f1']} "
          f"({s['correct']} of {s['gold']} gold facts found, {s['extracted']} extracted)")
    if args.show:
        for k in s["missed"][: args.show]:
            print(f"  missed: {' '.join(k)}")
        for k in s["wrong"][: args.show]:
            print(f"  wrong:  {' '.join(k)}")
    print(f"saved {app.var / 'extracted.json'}  (next: graphy build --source extracted)")


def cmd_communities(app: App, args) -> None:
    comms = app.communities(_llm(args) if args.summarize else None)
    for c in comms:
        print(f"--- community {c.id} ({len(c.members)} entities, {len(c.facts)} facts)")
        print(c.summary if args.summarize else ", ".join(app.graph.name(m) for m in c.members))


def cmd_ask(app: App, args) -> None:
    if args.no_llm:
        print(app.context(args.question, args.mode, args.k))
        return
    text, ctx = app.ask(args.question, args.mode, _llm(args), args.k)
    if args.show_context:
        print(ctx, "\n" + "-" * 60)
    print(text)
    if args.mode in ("graph", "hybrid"):
        lines = graphrag.evidence(text, graphrag.local_search(args.question, app.graph), app.graph)
        if lines:
            print("\nEvidence from the graph:")
            print("\n".join(f"  {line}" for line in lines))


def cmd_eval(app: App, args) -> None:
    llm = _llm(args) if args.answers else None
    rows = []
    for q in app.questions():
        for mode in args.modes:
            if mode == "global" and q["kind"] != "global":
                continue
            if mode == "global":
                if not llm:
                    continue
                ans, ctx = app.ask(q["question"], mode, llm)
            else:
                ctx = app.context(q["question"], mode, args.k)
                ans = graphrag.answer(q["question"], ctx, llm) if llm else ""
            r = Row(q["id"], q["kind"], mode, context_recall(ctx, q["must"]), len(ctx.split()))
            if llm:
                r.correct, r.answer = is_correct(ans, q["must"], q.get("must_not", [])), ans
            rows.append(r)
            if args.verbose:
                mark = "" if r.correct is None else (" ✓" if r.correct else " ✗")
                print(f"{q['id']} {mode:6} recall {r.recall:.2f}{mark}  {q['question']}")
    print(summarise(rows))
    if args.save:
        with open(args.save, "w") as fh:
            json.dump([r.__dict__ for r in rows], fh, indent=1)


def cmd_viz(app: App, args) -> None:
    from .viz import to_html
    to_html(app.graph, app.ontology, args.out, inferred=args.inferred)
    print(f"wrote {args.out}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="graphy", description="Taxonomy, ontology and GraphRAG")
    p.add_argument("--model", help="Ollama model (default $GRAPHY_MODEL or qwen3.5:4b)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("taxonomy", help="show / search / export the product taxonomy")
    s.add_argument("action", choices=["show", "find", "export"])
    s.add_argument("text", nargs="?", default="")
    s = sub.add_parser("ontology", help="show / check / export (OWL) the ontology")
    s.add_argument("action", choices=["show", "check", "export"])
    s = sub.add_parser("build", help="build the graph and run inference")
    s.add_argument("--source", choices=["gold", "extracted"], default="gold")
    s = sub.add_parser("facts", help="everything the graph knows about one entity")
    s.add_argument("name")
    s = sub.add_parser("path", help="how two entities are connected")
    s.add_argument("a"); s.add_argument("b")
    s = sub.add_parser("why", help="explain an inferred fact")
    s.add_argument("subject"); s.add_argument("relation"); s.add_argument("object")
    s = sub.add_parser("extract", help="build a graph from the documents with an LLM")
    s.add_argument("--show", type=int, default=10, help="how many rejects/misses to print")
    s.add_argument("--gleanings", type=int, default=0, help="extra 'what did you miss?' rounds per document")
    s.add_argument("--strict", action="store_true", help="reject instead of repairing (no flips, no range typing)")
    s = sub.add_parser("communities", help="cluster the graph (GraphRAG global search)")
    s.add_argument("--summarize", action="store_true", help="write a report per community with the LLM")
    s = sub.add_parser("ask", help="answer a question")
    s.add_argument("question")
    s.add_argument("--mode", choices=["rag", "graph", "hybrid", "global"], default="graph")
    s.add_argument("-k", type=int, default=4, help="text chunks for rag/hybrid")
    s.add_argument("--no-llm", action="store_true", help="only print the retrieved context")
    s.add_argument("--show-context", action="store_true")
    s = sub.add_parser("eval", help="compare retrieval modes on data/questions.yaml")
    s.add_argument("--modes", nargs="+", default=["rag", "graph", "hybrid"])
    s.add_argument("-k", type=int, default=4)
    s.add_argument("--answers", action="store_true", help="also generate and score answers (needs a model)")
    s.add_argument("--save", help="write per-question rows to this JSON file")
    s.add_argument("-v", "--verbose", action="store_true")
    s = sub.add_parser("viz", help="write an interactive HTML view of the graph")
    s.add_argument("out", nargs="?", default="var/graph.html")
    s.add_argument("--inferred", action="store_true", help="include inferred facts")

    args = p.parse_args(argv)
    app = App()
    {"taxonomy": cmd_taxonomy, "ontology": cmd_ontology, "build": cmd_build, "facts": cmd_facts,
     "path": cmd_path, "why": cmd_why, "extract": cmd_extract, "communities": cmd_communities,
     "ask": cmd_ask, "eval": cmd_eval, "viz": cmd_viz}[args.cmd](app, args)


if __name__ == "__main__":
    main()
