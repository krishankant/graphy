# Lesson 7 · GraphRAG global search

**[← Lesson 6](06-local-search.md)** · **Concept: [05 GraphRAG](../concepts/05-graphrag.md)** · **Next: [Lesson 8 →](08-evaluate-and-ship.md)**

> **In this lesson** you answer a question no passage and no entity can answer, *"What are the main supply risks facing Quillon right now?"*, by splitting the graph into communities, having the model write one report per community in advance, and then mapping the question over the reports and reducing the answers.

## Words you'll meet

| Term | Plain meaning |
| --- | --- |
| **Global question** | About the whole collection: themes, risks, summaries |
| **Community** | A cluster of entities with many facts among themselves and few to the outside |
| **Modularity** | The score community detection maximises: how much denser inside than chance |
| **Louvain** | A fast modularity-based community detection algorithm |
| **Community report** | A short LLM-written summary of one community, made at indexing time |
| **Map-reduce** | Map: ask every report separately. Reduce: combine the useful partial answers |

## 1. Why local search can't do this

```bash
uv run graphy ask "What are the main supply risks facing Quillon right now?" --no-llm
```

```text
(no known entities found in the question)
```

"Supply risks" names no product, supplier or incident. Plain RAG does a little better (it finds incident chunks by similarity), but it sees at most k chunks, and nothing tells it that it has seen *all* the risks.

## 2. Communities

```bash
uv run graphy communities
```

```text
--- community 0 (14 entities, 22 facts)
Cascara Cherry Tea, Gluten, Greenbasket Markets, Harbor Street Roastery, Hazelnut Oat Latte, Huila Sunrise, Larkmouth, Morning Harbor Blend, Morning Harbor Ground, Oat Base, Oatwell Mills, Quillon Café Pier Street, Quillon Online Shop, Sidama Cascara
--- community 1 (13 entities, 17 facts)
Dark Fernhill Blend, Fernhill, Fernhill Roastery, INC-2026-11, Larkmouth Canning Plant, Milk, Northfield Dairy, Quillon Café Old Mill, Quillon Cold Brew, Sidama Bloom, Sidama Natural Heirloom, Vanilla Dairy Latte, Whole Milk
--- community 2 (7 entities, 8 facts)
Cooperativa Alto Huila, Fairtrade, Huila, Huila Washed Caturra, INC-2026-09, Sidama, Sidama Highlands Union
--- community 3 (5 entities, 6 facts)
Amberline Syrups, Hazelnut Syrup, INC-2026-07, Tree Nuts, Vanilla Syrup
--- community 4 (4 entities, 3 facts)
Finca Las Brisas, Huehue Washed Bourbon, Huehuetenango, Rainforest Alliance
--- community 5 (4 entities, 3 facts)
Kerinci Growers Group, Kerinci Wet-hulled, Organic, Sumatra
```

Nobody told the algorithm about Quillon's business, yet the clusters are recognisable: the Larkmouth/Harbor Street side, the Fernhill side **with its outage**, the Huila supply **with the frost**, the syrup supplier **with the cross-contact**, and one small cluster per remaining farm. Each incident landed in the community it concerns.

```python
def communities(kg, seed=7):
    skip = {e.id for e in kg.entities.values() if e.type in ("Category", "Country", "County")}
    g = nx.Graph()
    for f in kg.facts.values():
        if not f.inferred and f.s not in skip and f.o not in skip:
            g.add_edge(f.s, f.o)
    return nx.community.louvain_communities(g, seed=seed)
```

| Choice | Why |
| --- | --- |
| Stated facts only | Inferred facts (e.g. every product `inCategory` *All Products*) add edges that connect everything |
| Categories, countries and counties left out | Hubs: one *Wessmoor* node would glue both towns' clusters together |
| A fixed `seed` | Louvain is randomised; a seed makes the lesson reproducible |
| Louvain, not Leiden | Louvain ships with networkx. Leiden (used by the GraphRAG paper) guarantees connected communities; Louvain can return "badly connected" ones ([Traag et al., 2019](https://www.nature.com/articles/s41598-019-41695-z)). At this size you can check the output by eye. |

## 3. Community reports (indexing time)

```bash
uv run graphy communities --summarize
```

Two of the six reports qwen3.5:4b wrote (real output):

> **Amberline Syrups Ingredient Supply Chain and Incident Report.** Amberline Syrups acts as the sole supplier for both Hazelnut Syrup and Vanilla Syrup within Quillon Coffee Co.'s knowledge graph. While Hazelnut Syrup explicitly contains Tree Nuts, an incident labeled INC-2026-07 was reported by Amberline Syrups and specifically affects the Vanilla Syrup product. This event involves the Tree Nuts allergen, indicating a potential cross-contamination or labeling error…

> **Report on Fairtrade Coffee Farms and Frost Incident in Huila.** The group consists of two Fairtrade-certified coffee farms, Cooperativa Alto Huila and Sidama Highlands Union… A significant incident occurred involving this specific coffee lot and its producer, as INC-2026-09 was reported by Cooperativa Alto Huila due to frost affecting both the Huila Washed Caturra and the farm itself.

The prompt gives the model only that community's facts (with sources) and asks for a title plus 3–5 sentences that "name every entity involved in an incident". The reports are written **once** and cached; every global question reuses them.

## 4. Map, then reduce (query time)

```mermaid
flowchart LR
    Q[question] --> M0[report 0] & M1[report 1] & M2[report 2] & M3[report 3] & M4[report 4] & M5[report 5]
    M0 & M1 & M2 & M3 & M4 & M5 --> F["keep points with score > 0,<br/>most helpful first"]
    F --> R[reduce: one answer]
```

```python
# map: one call per community report
raw = llm.complete(
    f"Question: {question}\n\nReport:\n{c.summary}\n\n"
    'Using only the report, list the points that help answer the question. Reply as JSON: '
    '{"points": ["..."], "score": <0-100, how much this report helps>}', json_mode=True)
# reduce: one call over the helpful points
text = llm.complete(f"Question: {question}\n\nNotes gathered from community reports, "
                    f"most useful first:\n{notes}\n\nWrite the answer using only these notes.")
```

```bash
uv run graphy ask "What are the main supply risks facing Quillon right now?" --mode global
```

Real answer:

```text
Based on the notes provided, the main supply risks facing Quillon right now are:

*   Incident INC-2026-11: Affects the Fernhill Roastery facility, which produces beans used in
    Sidama Bloom and Dark Fernhill Blend. This incident is caused by a frost affecting the Huila
    Washed Caturra green coffee lot and Cooperativa Alto Huila's farm (reported as INC-2026-09).
*   Incident INC-2026-07: Reported by Amberline Syrups, specifically affecting the Vanilla Syrup product.
```

All three incidents are there, which no other mode managed (lesson 8). But read it closely: **the reduce step merged two incidents**. The Fernhill outage was *not* "caused by a frost"; that's the separate Huila incident. Each report was right. The error happened when one model call stitched points from different reports together. Ways to reduce this:

- ask the reduce step to keep one bullet per source report, and label each bullet with its community;
- keep the report title with each point, so points from different reports stay visibly separate;
- use a stronger model for the reduce step only (it's one call per question).

## 5. Cost

| Step | Calls (Quillon) | When |
| --- | --- | --- |
| Community reports | 6 | once, at indexing time |
| Map | 6 | per global question |
| Reduce | 1 | per global question |

Six communities is tiny. The GraphRAG paper builds communities **at several levels** (a hierarchy), so a large corpus can answer from a few high-level reports instead of thousands of small ones.

## Exercises

1. Change Louvain's `seed` and re-run `communities`. Which groupings are stable? Which move?
2. Fix the merged-incident error with the first remedy above, and re-run q11.
3. Add a "level 2": run Louvain on a graph whose nodes are the level-1 communities. How many top-level groups do you get, and what would their reports say?

## 🎬 Episode notes

- **Hook:** "Some questions aren't about anything in particular. Here's how GraphRAG answers 'what should I worry about?'"
- **Demo:** `communities` (watch the incidents land in their clusters), then the global answer.
- **Visual:** the graph coloured by community; then the merged-incident sentence circled in red.

## Key terms

global question · community · modularity · Louvain / Leiden · community report · map-reduce · hierarchy

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- Blondel et al. (2008). *Fast unfolding of communities in large networks.* [arXiv:0803.0476](https://arxiv.org/abs/0803.0476)
- Traag, Waltman & van Eck (2019). *From Louvain to Leiden: guaranteeing well-connected communities.* [Scientific Reports](https://www.nature.com/articles/s41598-019-41695-z)
