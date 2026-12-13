"""See the graph: an interactive HTML page (vis-network) or a Mermaid diagram."""
from __future__ import annotations

import json
from pathlib import Path

from .kg import Fact, KnowledgeGraph
from .ontology import Ontology

COLOURS = {  # by top-level class
    "Organization": "#4C78A8", "SalesChannel": "#F58518", "Facility": "#54A24B",
    "Place": "#B279A2", "Material": "#E45756", "Allergen": "#FF9DA6",
    "Certification": "#9D755D", "Incident": "#000000", "Category": "#BAB0AC",
}


def top_class(onto: Ontology, cls: str) -> str:
    return onto.superclasses(cls)[-1]


def to_html(kg: KnowledgeGraph, onto: Ontology, out: str | Path, inferred: bool = False) -> None:
    nodes = [{"id": e.id, "label": e.name, "title": e.type,
              "color": COLOURS.get(top_class(onto, e.type), "#888"),
              "font": {"color": "#222"}} for e in kg.entities.values()]
    edges = [{"from": f.s, "to": f.o, "label": f.r, "arrows": "to",
              "dashes": f.inferred, "color": {"color": "#c33" if f.inferred else "#999"}}
             for f in kg.facts.values() if inferred or not f.inferred]
    legend = " ".join(f'<span style="background:{c};color:#fff;padding:2px 6px;'
                      f'border-radius:4px;margin:2px">{k}</span>' for k, c in COLOURS.items())
    Path(out).write_text(f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Quillon knowledge graph</title>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>body{{font-family:system-ui;margin:0}}#g{{height:92vh}}header{{padding:8px}}</style>
</head><body><header><b>Quillon knowledge graph</b> — {len(nodes)} entities, {len(edges)} facts
{'(red dashed = inferred)' if inferred else ''}<br>{legend}</header><div id="g"></div>
<script>
new vis.Network(document.getElementById('g'),
  {{nodes: new vis.DataSet({json.dumps(nodes)}), edges: new vis.DataSet({json.dumps(edges)})}},
  {{physics: {{solver: 'forceAtlas2Based', stabilization: {{iterations: 300}}}},
    edges: {{font: {{size: 9, align: 'middle'}}, smooth: {{type: 'dynamic'}}}},
    nodes: {{shape: 'dot', size: 12}}}});
</script></body></html>""")


def to_mermaid(kg: KnowledgeGraph, facts: list[Fact]) -> str:
    lines = ["graph LR"]
    for f in facts:
        arrow = "-.->" if f.inferred else "-->"
        lines.append(f'  {f.s.replace("-", "_")}["{kg.name(f.s)}"] {arrow}|{f.r}| '
                     f'{f.o.replace("-", "_")}["{kg.name(f.o)}"]')
    return "\n".join(lines)
