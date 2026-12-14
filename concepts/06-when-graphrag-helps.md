# 06 · When GraphRAG helps (and when it doesn't)

**[← 05 GraphRAG](05-graphrag.md)** · **[Concepts](README.md)** · **Lesson: [8 Evaluate, then ship](../lessons/08-evaluate-and-ship.md)** · **[07 Tables vs documents →](07-tables-vs-documents.md)**

> **The idea in one sentence.** A knowledge graph pays off when your questions depend on **connections between facts kept in different places**, or on **categories and rules**, and when you can afford to **build and maintain the graph well**. Otherwise, plain RAG is cheaper and just as good.

## Words you'll meet

| Term | Plain meaning |
| --- | --- |
| **Connectedness** | How much the answers depend on facts linking other facts |
| **Extraction ceiling** | GraphRAG can't answer from facts the graph doesn't contain |
| **Curation** | People reviewing and fixing the graph: aliases, rejected facts, key relations |
| **Equal budget** | Comparing methods at similar context size and cost |

## 1. A decision guide

```mermaid
flowchart TB
    A{"Do your important questions need<br/>facts from several documents joined up?"} -->|no| R1["Plain RAG<br/>(add hybrid search and reranking first)"]
    A -->|yes| B{"Do users ask 'list all X in category Y'<br/>or rely on rules like 'if A then B'?"}
    B -->|yes| G1["Taxonomy + ontology + graph:<br/>categories and rules pay off"]
    B -->|no| C{"Are the documents about a stable set of<br/>entity types (products, suppliers, cases)?"}
    C -->|yes| G2["GraphRAG local search,<br/>served as hybrid"]
    C -->|no, free-form narrative| D{"'Main themes' / 'big picture' questions?"}
    D -->|yes| G3["GraphRAG global search<br/>(community reports)"]
    D -->|no| R2["Agentic RAG: let the model<br/>search again, step by step"]
```

## 2. Where it helps

| Situation | Why a graph helps | Example |
| --- | --- | --- |
| **Impact and traceability**: "what does X affect?" | Rules propagate along `uses`/`producedAt` | a recall, an outage, a vulnerable library in a software bill of materials |
| **Compliance and lineage** | Every fact has provenance; answers come with evidence chains | food traceability: the US FDA's Food Traceability Rule exists to allow "faster identification and rapid removal of potentially contaminated food from the market" ([FDA](https://www.fda.gov/food/food-safety-modernization-act-fsma/fsma-final-rule-requirements-additional-traceability-records-certain-foods)) |
| **Category questions** | A taxonomy plus an inheritance rule answers "all X" exactly | "all whole bean coffees", "all Class II devices" |
| **Shared vocabulary across teams** | One ontology, one meaning of "supplier" | product catalogues ([Dong et al., 2020](https://arxiv.org/abs/2006.13473)), clinical terminology ([SNOMED CT](https://www.snomed.org/what-is-snomed-ct)) |
| **Big-picture questions over many documents** | Community reports summarise the whole corpus | "what are the main themes?" ([Edge et al., 2024](https://arxiv.org/abs/2404.16130)) |

## 3. Where it doesn't

| Situation | Why not |
| --- | --- |
| Questions answered by one passage (FAQs, policies, how-tos) | Plain RAG already works; the graph adds cost and nothing else |
| Documents change faster than you can re-extract and curate | A stale graph answers confidently from old facts |
| No stable entity types (essays, chat logs, mixed topics) | An ontology has nothing to hold on to; extraction becomes noisy |
| No budget for indexing-time LLM calls | Extraction is an LLM call per chunk (plus gleaning); global search adds reports |
| No one to curate | The extraction ceiling (below) sets your accuracy |

## 4. The extraction ceiling

GraphRAG answers from the graph. If extraction drops a fact or an alias, local search can't recover it, however good the answering model is. In this course:

| Graph | Extraction F1 | GraphRAG local, correct answers |
| --- | --- | --- |
| hand-checked gold | 1.00 | 7/11 (hybrid: 9/11) |
| built by qwen3.5:4b with the ontology, repairs and one gleaning round | 0.90 | **4/11**, the same as plain RAG |

The missing 10% was concentrated exactly where the questions needed it: one incident's facts, all location facts, and every alias. That's typical: the facts that are hardest to extract (implicit, spread out, or named loosely) are often the ones that make multi-hop questions hard in the first place.

**What closes the gap:** a schema in the prompt (lesson 5), validation and repair, gleaning, smaller chunks, extracting **aliases and descriptions** as well as facts, and **human curation** of the facts your key questions depend on. GraphRAG is a data-quality project as much as an AI project.

## 5. Costs at a glance

| | Plain RAG | GraphRAG |
| --- | --- | --- |
| Up-front design | chunking, embeddings | + taxonomy, ontology, gold sample, entity resolution |
| Indexing per document | embed | + 1–2 LLM calls to extract (more with gleaning), re-infer |
| Per local question | 1 search + 1 answer | entity linking + graph walk (cheap) + 1 answer |
| Per global question | – | 1 call per community report + 1 reduce |
| Maintenance | re-embed changed chunks | re-extract, re-resolve, re-infer, re-summarise; curate |

## 6. Measured on Quillon (lesson 8)

| | Plain RAG k=4 | Plain RAG k=8 | GraphRAG local | Hybrid | Global |
| --- | :-: | :-: | :-: | :-: | :-: |
| multi-hop (4) | 0/4 | 0/4 | 2/4 | **3/4** | – |
| all (11) | 4/11 | 5/11 | 7/11 | **9/11** | 1/1 (the global question) |
| context words | 157 | 323 | 364 | 523 | 419 |

The pattern matches the decision guide: no gain on single-hop questions, a large gain on multi-hop and category questions, and global search as the only route to the big-picture question. All of it depends on the graph being right.

## Key terms

connectedness · impact analysis · traceability · extraction ceiling · curation · equal budget · hybrid · agentic RAG

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- Dong et al. (2020). *AutoKnow.* [arXiv:2006.13473](https://arxiv.org/abs/2006.13473)
- US FDA. *FSMA Final Rule on Requirements for Additional Traceability Records for Certain Foods.* [fda.gov](https://www.fda.gov/food/food-safety-modernization-act-fsma/fsma-final-rule-requirements-additional-traceability-records-certain-foods)
- SNOMED International. *What is SNOMED CT?* [snomed.org](https://www.snomed.org/what-is-snomed-ct)
