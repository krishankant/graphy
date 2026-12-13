# Lesson 6 · GraphRAG local search

**[← Lesson 5](05-extraction.md)** · **Concept: [05 GraphRAG](../concepts/05-graphrag.md)** · **Next: [Lesson 7 →](07-global-search.md)**

> **In this lesson** you answer questions from the graph: link the question to entities, collect the facts around them (paths first, then the neighbourhood), hand those facts to the model, and back the answer with evidence chains that cite documents. This is the fix for lesson 1's failure.

## Words you'll meet

| Term | Plain meaning | Here |
| --- | --- | --- |
| **Entity linking** | Finding graph entities named in the question | "the frost in Huila" → *INC-2026-09* |
| **Seed** | A linked entity: the starting point of the walk | *INC-2026-07* |
| **Neighbourhood** | Facts within *n* hops of the seeds | 2 hops by default |
| **Hub** | A node with very many facts; walking through it floods the context | *Larkmouth Canning Plant*, *All Products* |
| **Evidence chain** | The facts linking a question entity to an answer item | incident → latte → café |

## 1. The four steps

```mermaid
flowchart LR
    Q[question] --> L["1 · link entities<br/>names + aliases,<br/>longest first"]
    L --> P["2 · paths between<br/>linked entities"]
    L --> N["3 · neighbourhood<br/>≤ 2 hops, nearest first,<br/>inferred facts first"]
    P --> C["4 · cap at 40 facts,<br/>write as sentences<br/>with types + sources"]
    N --> C
    C --> M[LLM answers]
    M --> E["evidence chains<br/>from the graph"]
```

### Step 1 · Entity linking

```python
def link_entities(question: str, kg: KnowledgeGraph) -> list[str]:
    names = sorted(((n, e.id) for e in kg.entities.values() for n in [e.name, *e.aliases]),
                   key=lambda x: -len(x[0]))          # longest names first
    ...
    for m in re.finditer(rf"(?<!\w){re.escape(name)}(?:e?s)?(?!\w)", question, re.IGNORECASE):
        if any(m.start() < e and s < m.end() for s, e in taken):
            continue                                   # a longer name already owns this text
```

| Question text | Links to | Why |
| --- | --- | --- |
| "the **frost in Huila**" | INC-2026-09 | an alias; it claims the span before "Huila" (the region) can |
| "**Fernhill Roastery**" | Fernhill Roastery, not Fernhill | longest match wins |
| "**whole bean coffees**" | the Whole Bean Coffee category | plurals allowed |
| "Who is Quillon's CEO?" | nothing | prints `(no known entities found in the question)` |

Linking is a **string match against names and aliases**. That makes it fast and transparent, and it makes the aliases essential: lesson 8 shows what happens on a graph that has none.

### Step 2 · Paths first

If the question links two or more entities, the shortest path between each pair goes to the top of the context. For "Which **Fairtrade**-certified farm grows coffee used in the **Hazelnut Oat Latte**?":

```text
Hazelnut Oat Latte uses Morning Harbor Blend            [05-ready-to-drink.md]
Morning Harbor Blend uses Huila Washed Caturra          [04-whole-bean-and-ground.md]
Cooperativa Alto Huila supplies Huila Washed Caturra    [01-coffee-farms.md]
Cooperativa Alto Huila hasCertification Fairtrade       [01-coffee-farms.md]
```

Those four facts *are* the four hops.

### Step 3 · Neighbourhood

Then every fact within 2 hops of any seed, nearest first. Within a hop, **inferred facts come first**, because a rule has already done the hops for us. For the frost question, the first six lines of context are:

```text
Entities in the question: INC-2026-09 (Incident)
Facts from the knowledge graph:
- INC-2026-09 (Incident) affects Huila Sunrise (Product) (derived by rule 'incident-reaches-users') [09-incident-2026-09-frost.md, 04-whole-bean-and-ground.md]
- INC-2026-09 (Incident) affects Morning Harbor Blend (Product) (derived by rule 'incident-reaches-users') [...]
- INC-2026-09 (Incident) affects Morning Harbor Ground (Product) (derived by rule 'incident-reaches-users') [...]
- INC-2026-09 (Incident) affects Hazelnut Oat Latte (Product) (derived by rule 'incident-reaches-users') [...]
```

The answer is the first four facts. Compare lesson 1, where plain RAG's top chunks were about the wrong incidents.

**Hubs are not walked through** beyond the first hop (`hub_degree=20`): otherwise one county or one canning plant would pull every product into every answer.

### Step 4 · Format

Each fact becomes one sentence with **entity types** (so the model can tell a product from an ingredient) and **sources** (for an inferred fact, the documents its proof rests on, via `sources_of`).

## 2. Ask

```bash
uv run graphy ask "Which stores sell a product affected by incident INC-2026-07?"
```

```text
Quillon Café Pier Street, Quillon Café Old Mill

Evidence from the graph:
  INC-2026-07 (Incident) affects Vanilla Dairy Latte (Product) (derived by rule 'incident-reaches-users') [08-incident-2026-07-syrup.md, 05-ready-to-drink.md]
  Quillon Café Pier Street (Store) sells Vanilla Dairy Latte (Product) [07-stores.md]
  Quillon Café Old Mill (Store) sells Vanilla Dairy Latte (Product) [07-stores.md]
```

The same question with plain RAG (`--mode rag`) answered **"Amberline"**: the syrup supplier, the only company its wrong-incident chunks mentioned.

**Evidence comes from the graph, not from the model.** `graphrag.evidence` finds every entity the answer names, then the shortest chain of *context facts* from a question entity to it, and prints each fact with its source. A small model may forget to cite, or cite the wrong file; the graph doesn't. If the answer names something with **no** evidence chain, that is a red flag worth surfacing in a real app.

## 3. Hybrid mode

`--mode hybrid` gives the model the graph facts **and** the top-k text chunks. Text keeps details the ontology doesn't model (the frost hit "two nights in late August"; Cold Brew steeps "for 18 hours"); the graph keeps the connections. In lesson 8 hybrid is the most accurate mode overall, at the cost of the largest context.

## 4. Where local search breaks

| Situation | What happens | Remedy |
| --- | --- | --- |
| The question names nothing in the graph ("What are the main risks?") | empty context | global search (lesson 7), or hybrid |
| A common word is also a category ("coffee used in…") | the *Coffee* category is linked, adding taxonomy noise | stop-list very general categories, or link categories only when asked about |
| The answer needs a fact the graph lacks | correct-looking but incomplete answer | better extraction (lesson 5); hybrid text as a fallback |
| The context is right but the model reasons badly | wrong answer despite perfect retrieval | a stronger model; or answer list questions with a graph query instead of the LLM (exercise 3) |

The last row is not hypothetical. On "Which Fairtrade-certified farm grows coffee used in the Hazelnut Oat Latte?", the context held the exact four-fact path above, and qwen3.5:4b still answered *"Sidama Highlands Union, Cooperativa Alto Huila"*. It added the other Fairtrade farm from the neighbourhood. Retrieval did its job; the 4B model's reasoning didn't.

## Exercises

1. Set `hops=1` in `local_search`. Which questions in `data/questions.yaml` lose context recall? Which become *more* accurate because the context is shorter?
2. Ask "Is Fernhill Roastery in Fernhill?" with `--no-llm`. Find the line that answers it. Which rule or transitive relation produced it?
3. For "which X are affected by Y" questions, skip the LLM: read the `affects` facts straight from the graph. Compare the result with the model's answer on q04 and q06. When is a graph query better than an LLM answer?

## 🎬 Episode notes

- **Hook:** "Same question as episode 1. This time: the right two cafés, and the receipts."
- **Demo:** `ask` in rag mode ("Amberline"), then graph mode with the evidence chains.
- **Visual:** the HTML graph with the path incident → latte → two cafés lit up.

## Key terms

entity linking · seed · path · neighbourhood · hub · inferred-first ranking · evidence chain · hybrid retrieval

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- Gutiérrez et al. (2024). *HippoRAG* (an alternative way to walk the graph: Personalized PageRank from the question's entities). [arXiv:2405.14831](https://arxiv.org/abs/2405.14831)
