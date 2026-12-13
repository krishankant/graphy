# 05 · GraphRAG: retrieval that follows connections

**[← 04 Knowledge graphs](04-knowledge-graphs.md)** · **[Concepts](README.md)** · **Next: [06 When it helps →](06-when-graphrag-helps.md)**

> **The idea in one sentence.** GraphRAG builds a knowledge graph from your documents *before* any question arrives, then answers by retrieving **connected facts** from that graph (local search) or **pre-written summaries of graph communities** (global search), instead of only the passages most similar to the question.

## Words you'll meet

| Term | Plain meaning | Quillon example |
| --- | --- | --- |
| **Indexing time** | Work done once, when documents arrive | extracting facts, building the graph, writing community summaries |
| **Query time** | Work done per question | linking entities, walking the graph, answering |
| **Entity linking** | Finding which graph nodes a question mentions | "the frost in Huila" → *INC-2026-09* |
| **Local search** | Answer from the neighbourhood of the question's entities | the incident, what it affects, who sells that |
| **Global search** | Answer from summaries of the whole graph | "What are our main supply risks?" |
| **Community** | A group of nodes more connected to each other than to the rest | the Fernhill cluster: roastery, its products, the outage |
| **Community detection** | An algorithm that finds communities | Louvain, Leiden |
| **Community report** | An LLM-written summary of one community, made at indexing time | "Fernhill Roastery is offline; four products depend on it…" |
| **Map-reduce** | Ask each report separately (map), then combine the useful parts (reduce) | — |

## 1. The pipeline

The name and the best-known recipe come from Microsoft Research: *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* ([Edge et al., 2024](https://arxiv.org/abs/2404.16130); code at [github.com/microsoft/graphrag](https://github.com/microsoft/graphrag)). Their starting point: "RAG fails on global questions directed at an entire text corpus, such as 'What are the main themes in the dataset?'"

```mermaid
flowchart TB
    subgraph I["Indexing time (once)"]
        D[Documents] --> X["1 · Extract entities & relations<br/>(LLM, guided by an ontology)"]
        X --> R["2 · Resolve duplicates<br/>& validate against the ontology"]
        R --> G[(Knowledge graph)]
        G --> F["3 · Infer: apply rules"]
        F --> G
        G --> C["4 · Detect communities"]
        C --> S["5 · Summarise each community<br/>(LLM)"]
    end
    subgraph Q["Query time (per question)"]
        q[Question] --> L["Link entities"]
        L --> W["Local: walk the graph<br/>→ facts + paths + sources"]
        q --> M["Global: map over community reports<br/>→ reduce to one answer"]
        W --> A[LLM answers with citations]
        M --> A
    end
    G -.-> W
    S -.-> M
```

Steps 1, 2, 4 and 5 follow the paper. Step 3 (rules from an ontology) is what a **curated ontology** adds: the original GraphRAG extracts free-form entity types and has no rule engine.

## 2. Indexing, step by step

### Step 1 · Extraction
An LLM reads each document (or chunk) and lists entities with types, and relationships between them. Giving the model **your ontology's classes and relations** in the prompt makes the output consistent: it can only say `supplies`, never "provides", "sells to" and "is the vendor of" for the same thing.

### Step 2 · Validation and resolution
Every extracted fact goes through the ontology checks (page 03, §2.1) and every name through entity resolution (page 04, §5). This is where a schema pays for itself: rejected facts come with a reason, so you can see *what kind* of mistakes the model makes.

### Step 3 · Inference
Rules add the facts nobody wrote: the frost reaches the latte, the latte contains tree nuts. These shortcuts often turn a 3-hop question into a 1-hop lookup.

### Step 4 · Community detection
A community is a cluster of nodes with many links inside and few links outside. The paper uses the **Leiden** algorithm. Leiden fixed a flaw in the older **Louvain** algorithm ([Blondel et al., 2008](https://arxiv.org/abs/0803.0476)), which "may yield arbitrarily badly connected communities", in tests "up to 25% of the communities are badly connected and up to 16% are disconnected" ([Traag et al., 2019](https://www.nature.com/articles/s41598-019-41695-z)). graphy uses Louvain because it ships with networkx, and checks the result on a graph small enough to inspect by eye.

On Quillon's graph, Louvain finds six communities that match the business: the Harbor Street/Larkmouth cluster, the Fernhill cluster with its outage, the Huila cluster with the frost, the syrup cluster with the cross-contact incident, and one small cluster per remaining farm.

### Step 5 · Community reports
An LLM writes a short report for each community **once**, at indexing time. These reports are what global search reads.

## 3. Query time

### Local search: for questions about specific things

```mermaid
flowchart LR
    Q["Which stores sell a product<br/>affected by INC-2026-07?"] --> L[Link: INC-2026-07]
    L --> H1["Hop 1<br/>affects Vanilla Syrup<br/>affects Vanilla Dairy Latte <i>(inferred)</i>"]
    H1 --> H2["Hop 2<br/>Pier Street sells Vanilla Dairy Latte<br/>Old Mill sells Vanilla Dairy Latte"]
    H2 --> C["Context: typed facts<br/>+ sources"]
```

graphy's local search, in order:

1. **Link** the question to graph entities by name and alias, longest match first ("Fernhill Roastery" beats "Fernhill"), plurals allowed.
2. **Paths first**: if the question names two or more entities, the shortest path between each pair goes to the top. Those paths *are* the hops.
3. **Neighbourhood**: every fact within 2 hops, nearest first, inferred facts first within each hop (they are shortcuts). Busy "hub" nodes aren't walked through, so one county node doesn't drag in the whole graph.
4. **Cap** at 40 facts, each written as a sentence with entity types and sources:

```text
- INC-2026-07 (Incident) affects Vanilla Dairy Latte (Product) (derived by rule 'incident-reaches-users') [08-incident-2026-07-syrup.md, 05-ready-to-drink.md]
- Quillon Café Pier Street (Store) sells Vanilla Dairy Latte (Product) [07-stores.md]
```

### Global search: for questions about everything

1. **Map**: send the question to *each* community report: "list the points that help, and score how much this report helps (0–100)".
2. **Reduce**: drop zero-scoring reports, sort the rest, and have the LLM write one answer from the gathered points.

Edge et al. report that, for "global sensemaking questions over datasets in the 1 million token range", this gives "substantial improvements over a conventional RAG baseline for both the comprehensiveness and diversity of generated answers" ([arXiv:2404.16130](https://arxiv.org/abs/2404.16130)).

## 4. The GraphRAG family

| System | Key idea | Source |
| --- | --- | --- |
| **GraphRAG** (Microsoft) | LLM-extracted graph, Leiden communities, pre-written community reports; local and global search | [Edge et al., 2024](https://arxiv.org/abs/2404.16130) |
| **LightRAG** | Graph structures combined with vectors; "dual-level retrieval" (specific entities and broad themes); incremental updates when new data arrives | [Guo et al., 2024](https://arxiv.org/abs/2410.05779) |
| **HippoRAG** | Knowledge graph + Personalized PageRank, inspired by how the hippocampus indexes memories; up to 20% better on multi-hop QA, and "10-30 times cheaper and 6-13 times faster" than iterative retrieval | [Gutiérrez et al., 2024](https://arxiv.org/abs/2405.14831) |
| **Ontology-guided GraphRAG** (this course) | A small curated ontology constrains extraction, validates facts and supplies inference rules | — |

## 5. What it costs

| Cost | Plain RAG | GraphRAG |
| --- | --- | --- |
| Indexing | Embed each chunk (cheap) | An LLM call per chunk to extract, plus one per community to summarise (expensive) |
| New documents | Embed and add | Extract, resolve, re-infer, possibly re-cluster and re-summarise |
| Query | One search | Entity linking + graph walk (cheap); global search = one LLM call per community |
| Design work | Little | An ontology, an entity-resolution strategy, an eval set |

Indexing cost is the main reason not to use GraphRAG by default. The next page covers when it's worth it.

## Key terms

GraphRAG · indexing vs query time · extraction · entity linking · local search · global search · community · Louvain / Leiden · community report · map-reduce · LightRAG · HippoRAG

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* [arXiv:2404.16130](https://arxiv.org/abs/2404.16130) · code: [microsoft/graphrag](https://github.com/microsoft/graphrag)
- Guo et al. (2024). *LightRAG: Simple and Fast Retrieval-Augmented Generation.* [arXiv:2410.05779](https://arxiv.org/abs/2410.05779)
- Gutiérrez et al. (2024). *HippoRAG: Neurobiologically Inspired Long-Term Memory for Large Language Models.* [arXiv:2405.14831](https://arxiv.org/abs/2405.14831)
- Blondel et al. (2008). *Fast unfolding of communities in large networks.* [arXiv:0803.0476](https://arxiv.org/abs/0803.0476)
- Traag, Waltman & van Eck (2019). *From Louvain to Leiden: guaranteeing well-connected communities.* [Scientific Reports](https://www.nature.com/articles/s41598-019-41695-z)
