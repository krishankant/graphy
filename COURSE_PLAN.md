# graphy: course plan

**[← Repository home](README.md)** · **[Concepts](concepts/README.md)**

---

Eight lessons, from "why plain RAG fails" to a measured GraphRAG application. Each lesson is one video episode of about 12–20 minutes, with a matching concept page for the theory. Everything runs locally and free: Python, a local embedding model and a small model in Ollama.

## How this course works

- **Concept first.** Each lesson has a concept page in [`concepts/`](concepts/README.md) that explains the idea in general terms, with diagrams, worked examples and real sources. Read it first if the idea is new.
- **The code is written; the lesson walks through it.** You read the code with the lesson beside it, run the commands, and see the same output the lesson shows.
- **One small company, start to finish.** Every lesson uses the same fictional business, Quillon Coffee Co.: 11 short documents about farms, suppliers, roasteries, products, cafés and three incidents.
- **Claims are measured.** Lesson 8 compares plain RAG and GraphRAG on 11 questions, with real model answers. Where the graph doesn't help, the lesson says so.
- **Tests run offline.** `uv run pytest` needs no model and no downloads.

## The lessons

| # | Lesson | Concept | You build | You see |
| :---: | --- | --- | --- | --- |
| 1 | [The problem](lessons/01-the-problem.md) | [01](concepts/01-why-structure.md) | setup; plain vector RAG over the documents | RAG returns the wrong incidents for an allergen question; multi-hop context recall 0.50 |
| 2 | [Build a taxonomy](lessons/02-taxonomy.md) | [02](concepts/02-taxonomy.md) | a product category tree with synonyms; SKOS export | "canned drinks or single origin beans?" mapped to the right shelves |
| 3 | [Design an ontology](lessons/03-ontology.md) | [03](concepts/03-ontology.md) | classes, relations, rules from competency questions; OWL export | a bad fact rejected with a reason; rules as OWL property chains |
| 4 | [Knowledge graph and inference](lessons/04-knowledge-graph.md) | [04](concepts/04-knowledge-graphs.md) | the graph, a rule engine, proof trees, an HTML view | 59 facts derived that no document states, each with a proof |
| 5 | [Extract the graph with an LLM](lessons/05-extraction.md) | [04](concepts/04-knowledge-graphs.md), [05](concepts/05-graphrag.md) | ontology-guided extraction, validation, entity resolution, scoring | what a 4B local model gets right and wrong, measured against the gold graph |
| 6 | [GraphRAG local search](lessons/06-local-search.md) | [05](concepts/05-graphrag.md) | entity linking, paths, neighbourhood retrieval, cited answers | the allergen question answered correctly, with sources |
| 7 | [GraphRAG global search](lessons/07-global-search.md) | [05](concepts/05-graphrag.md) | communities, community reports, map-reduce | "what are our main supply risks?" answered from the whole graph |
| 8 | [Evaluate, then ship](lessons/08-evaluate-and-ship.md) | [06](concepts/06-when-graphrag-helps.md) | the comparison, hybrid mode, and a checklist for your own data | where GraphRAG wins, where it ties, what it costs |

## Setup (about 15 minutes)

- [ ] Python 3.11+ and [uv](https://docs.astral.sh/uv/); then `uv sync`
- [ ] `uv run pytest -q`: 21 passed
- [ ] [Ollama](https://ollama.com) with `ollama pull qwen3.5:4b` (from lesson 5 on). Set `GRAPHY_MODEL` to use another model.

**Assumed background:** you can read Python and use a terminal. No machine-learning or graph background is needed.

## Code map

| File | Lesson | What it does |
| --- | --- | --- |
| `graphy/taxonomy.py` | 2 | load the category tree; navigate; find mentions; export SKOS |
| `graphy/ontology.py` | 3 | classes, relations, rules; validation; export OWL (with property chains) |
| `graphy/kg.py` | 4 | entities, facts with provenance; rule engine; proofs; paths; save/load |
| `graphy/extract.py` | 5 | LLM extraction prompt; validation; entity resolution; scoring against gold |
| `graphy/graphrag.py` | 6, 7 | entity linking; local search; communities; reports; map-reduce; answering |
| `graphy/rag.py` | 1 | the plain RAG baseline (paragraph chunks + bge-small embeddings) |
| `graphy/evaluate.py` | 8 | context recall, answer correctness, summary tables |
| `graphy/viz.py` | 4 | interactive HTML graph; Mermaid export |
| `graphy/cli.py`, `graphy/app.py` | all | the `graphy` command |
| `data/` | all | documents, taxonomy, ontology, gold graph, evaluation questions |
