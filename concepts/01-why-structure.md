# 01 · Why plain RAG needs structure

**[← Concepts](README.md)** · **Next: [02 Taxonomy →](02-taxonomy.md)**

> **The idea in one sentence.** Plain RAG finds *passages that look like the question*. Some questions are answered by facts that don't look like the question at all, only like *each other*. Taxonomies, ontologies and knowledge graphs record how facts connect, so a system can follow those connections instead of hoping similarity finds them.

## Words you'll meet

| Term | Plain meaning | Example |
| --- | --- | --- |
| **RAG** | Retrieval-augmented generation: find relevant text, then have a language model answer from it | Search the company wiki, paste the top 4 paragraphs into the prompt |
| **Chunk** | One piece of a document, the unit RAG retrieves | One paragraph of a product sheet |
| **Embedding** | A list of numbers that captures what a piece of text is about; similar texts get similar numbers | "frost in Huila" and "cold weather in Colombia" end up close together |
| **Single-hop question** | Answered by one passage | "Where is Sidama Bloom roasted?" |
| **Multi-hop question** | Needs several passages, where you can only find the later ones by reading the earlier ones | "Which *stores* sell a product affected by *the syrup incident*?" |
| **Global question** | About the whole collection, not any one passage | "What are our main supply risks?" |
| **Structure** | Explicit, machine-readable connections between things | `Hazelnut Oat Latte —uses→ Morning Harbor Blend` |

## 1. How plain RAG works, and where it breaks

```mermaid
flowchart LR
    Q[Question] --> E[Embed the question]
    E --> S[Find the k most similar chunks]
    S --> P[Paste them into the prompt]
    P --> L[LLM writes the answer]
```

This works well when **one passage resembles the question and contains the answer**. Ask "What does Oatwell Mills supply?" and the paragraph about Oatwell Mills is both the most similar text and the answer.

Now ask: *"Which stores sell a product affected by incident INC-2026-07?"* The answer needs three facts from three documents:

| Hop | Fact | Document | Does it look like the question? |
| --- | --- | --- | --- |
| 1 | INC-2026-07 affected **Vanilla Syrup** | incident report | Yes: it names the incident |
| 2 | **Vanilla Dairy Latte** is made with Vanilla Syrup | product sheet | No: no incident, no store |
| 3 | **Pier Street** and **Old Mill** sell Vanilla Dairy Latte | store list | No: no incident, no syrup |

Hops 2 and 3 are only findable through the answer to the previous hop. The names that link them, *Vanilla Syrup* and *Vanilla Dairy Latte*, are **bridge entities**: they aren't in the question. A retriever ranks passages by how similar they are to the question, so better embeddings, more chunks or reranking won't fix this reliably. In this course's own measurement, plain RAG with the top 4 chunks puts **none** of the required store names in front of the model for this question (lesson 1).

Researchers build benchmarks specifically because this is hard. HotpotQA has 113k questions that "require finding and reasoning over multiple supporting documents" ([Yang et al., 2018](https://arxiv.org/abs/1809.09600)). MuSiQue was built to stop systems cheating at multi-hop with shortcuts; there, a single-hop model "has a 30 point drop in F1" ([Trivedi et al., 2021](https://arxiv.org/abs/2108.00573)).

**Why not just paste in everything?** Long contexts are not a free fix either. Models use information at the start and end of a long prompt much better than information in the middle ([Liu et al., 2023, "Lost in the Middle"](https://arxiv.org/abs/2307.03172)), and every extra token costs time and money.

## 2. Three questions plain RAG struggles with

| Kind | Example | Why similarity fails |
| --- | --- | --- |
| **Multi-hop** | "Which stores sell a product affected by the syrup incident?" | The bridge facts don't resemble the question |
| **Category / is-a** | "List all whole bean coffees" | No document says "Huila Sunrise is a whole bean coffee"; it says "single-origin", and you have to *know* single-origin is a kind of whole bean |
| **Global** | "What are our main supply risks?" | No single passage is about "all the risks"; the answer is a summary of many |

## 3. The fix: write the connections down

Google described this shift in 2012, when it launched its Knowledge Graph: search should understand **"things, not strings"**. At launch the graph held "more than 500 million objects, as well as more than 3.5 billion facts about and relationships between these different objects" ([Google, 2012](https://blog.google/products/search/introducing-knowledge-graph-things-not/)).

Three tools, each building on the one before:

```mermaid
flowchart TB
    T["<b>Taxonomy</b><br/>what kinds of things are there?<br/><i>Cold Brew is a kind of Ready-to-Drink</i>"]
    O["<b>Ontology</b><br/>how may things connect, and what follows?<br/><i>a Product uses Materials; if an incident affects X, it affects what uses X</i>"]
    K["<b>Knowledge graph</b><br/>the actual facts, typed by the ontology<br/><i>Hazelnut Oat Latte uses Morning Harbor Blend</i>"]
    G["<b>GraphRAG</b><br/>answer questions by walking the graph<br/><i>incident → syrup → latte → stores</i>"]
    T --> O --> K --> G
```

| Tool | Answers | Analogy |
| --- | --- | --- |
| **Taxonomy** | "What kind of thing is this?" | The aisles and shelves of a supermarket |
| **Ontology** | "What kinds of connections are allowed, and what can we conclude?" | The rules of a board game |
| **Knowledge graph** | "What is actually connected to what?" | The game in progress: every piece, every move |
| **GraphRAG** | "Which connected facts answer this question?" | A player reading the board, not a pile of rule-book pages |

## 4. What this course builds

A small, complete application for **Quillon Coffee Co.**, a fictional coffee company with farms, suppliers, roasteries, products, cafés and three incidents. Its eleven short documents are deliberately ordinary, the kind of thing any company has. From them, the app builds:

1. a **taxonomy** of products (lesson 2)
2. an **ontology** of suppliers, materials, facilities, incidents and their rules (lesson 3)
3. a **knowledge graph** that derives facts nobody wrote down (lesson 4)
4. the same graph **extracted by an LLM** from the text (lesson 5)
5. **GraphRAG local search** for multi-hop questions (lesson 6)
6. **GraphRAG global search** for "big picture" questions (lesson 7)
7. an **evaluation** against plain RAG, so every claim is measured (lesson 8)

## Key terms

RAG · chunk · embedding · single-hop / multi-hop / global question · bridge entity · structure · "things, not strings"

## Sources

- Yang et al. (2018). *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering.* [arXiv:1809.09600](https://arxiv.org/abs/1809.09600)
- Trivedi et al. (2021). *MuSiQue: Multihop Questions via Single-hop Question Composition.* [arXiv:2108.00573](https://arxiv.org/abs/2108.00573)
- Liu et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts.* [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
- Singhal, A. (2012). *Introducing the Knowledge Graph: things, not strings.* [Google blog](https://blog.google/products/search/introducing-knowledge-graph-things-not/)
