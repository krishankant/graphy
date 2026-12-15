# graphy

**[Course plan](COURSE_PLAN.md)** · **[Concepts (start here)](concepts/README.md)** · **[Lesson 1](lessons/01-the-problem.md)** · **[Read it as a website](https://krishankant.github.io/graphy/)**

---

**graphy** is a course and a working application about three ideas that make AI answers over your own documents more reliable:

| Idea | One line |
| --- | --- |
| **Taxonomy** | a tree of categories: *Cold Brew is a kind of Ready-to-Drink* |
| **Ontology** | the kinds of things, how they may connect, and rules: *if an incident affects an ingredient, it affects every product that uses it* |
| **GraphRAG** | answer questions by walking a knowledge graph built from your documents, not only by finding similar text |

You build all three, step by step, for **Quillon Coffee Co.**, a small fictional coffee company with farms, suppliers, roasteries, products, cafés and three incidents. Then you measure the result against plain RAG on the same questions.

## Why it matters, in one example

> **"Which stores sell a product affected by incident INC-2026-07?"**

| | Plain RAG | GraphRAG |
| --- | --- | --- |
| What it retrieves | the 4 chunks that *look like an incident*, three of them about the wrong incidents | the incident → the syrup → the latte that uses it → the stores that sell it, each fact with its source |
| Answer (qwen3.5:4b, local) | "Amberline" (the syrup supplier: wrong) | "Quillon Café Pier Street, Quillon Café Old Mill", plus the evidence chain from the graph, citing `08-incident…md`, `05-ready-to-drink.md` and `07-stores.md` |

On the course's 11-question evaluation with the same local model, plain RAG gets **4/11** (0/4 multi-hop, even with twice the chunks), GraphRAG local search **7/11**, and hybrid (graph facts + text) **9/11**. On a graph the model extracted itself, GraphRAG drops back to 4/11. [Lesson 8](lessons/08-evaluate-and-ship.md) shows every number, every failure, and why.

## Quick start

```bash
uv sync                                  # Python 3.11+
uv run pytest -q                         # offline tests
uv run graphy taxonomy show              # the product tree
uv run graphy build                      # build the graph, run the rules: 59 facts inferred
uv run graphy why INC-2026-11 affects "Quillon Cold Brew"   # a proof, down to documents
uv run graphy ask "Which stores sell a product affected by incident INC-2026-07?" --no-llm

ollama pull qwen3.5:4b                   # for answers and LLM extraction
uv run graphy ask "Which stores sell a product affected by incident INC-2026-07?"
uv run graphy eval --answers             # plain RAG vs GraphRAG vs hybrid
```

## Commands

| Command | What it does |
| --- | --- |
| `graphy taxonomy show \| find TEXT \| export` | print the tree, find categories in text, export SKOS |
| `graphy ontology show \| check \| export` | print classes/relations/rules, validate the gold graph, export OWL |
| `graphy build [--source gold\|extracted]` | build the graph and run inference |
| `graphy facts NAME` | everything the graph knows about one thing (`*` = inferred) |
| `graphy why S R O` | the proof tree of an inferred fact |
| `graphy path A B` | how two things are connected |
| `graphy extract [--gleanings N] [--strict]` | build the graph from the documents with an LLM, scored against the gold graph |
| `graphy communities [--summarize]` | cluster the graph; write community reports |
| `graphy ask Q [--mode rag\|graph\|hybrid\|global] [--no-llm]` | answer a question |
| `graphy eval [--answers] [--modes ...]` | compare modes on `data/questions.yaml` |
| `graphy viz [FILE] [--inferred]` | interactive HTML view of the graph |

Settings: `GRAPHY_MODEL` (default `qwen3.5:4b`), `OLLAMA_HOST`, `GRAPHY_EMBEDDER=bow` (offline embedder for tests), `GRAPHY_VAR` (output folder, default `var/`).

## What's inside

No graph database and no RAG framework. The graph lives in networkx and JSON, so every step is code you can read, in about 1,500 lines of Python. It exports to the W3C standards (SKOS, OWL/RDF) when you want standard tools.

```text
graphy/      taxonomy.py  ontology.py  kg.py  extract.py  graphrag.py  rag.py  evaluate.py  viz.py  cli.py
data/        docs/ (11 documents)  taxonomy.yaml  ontology.yaml  gold.yaml  questions.yaml
concepts/    7 concept pages: theory, diagrams, real examples, sources
lessons/     8 lessons: one video episode each
tests/       offline tests
```
