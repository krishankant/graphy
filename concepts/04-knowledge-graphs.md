# 04 · Knowledge graphs: facts you can walk

**[← 03 Ontology](03-ontology.md)** · **[Concepts](README.md)** · **Next: [05 GraphRAG →](05-graphrag.md)**

> **The idea in one sentence.** A knowledge graph stores facts as **nodes** (things) joined by **edges** (named relationships), typed by an ontology, so a program can answer questions by *following connections* instead of matching words.

## Words you'll meet

| Term | Plain meaning | Quillon example |
| --- | --- | --- |
| **Node** (entity, vertex) | One thing | *Vanilla Dairy Latte* |
| **Edge** (relationship) | A named, directed link between two nodes | `uses` |
| **Triple** | One fact: subject, predicate, object | (Vanilla Dairy Latte, uses, Vanilla Syrup) |
| **Hop** | Following one edge | latte → syrup is one hop |
| **Neighbourhood** | Everything within *n* hops of a node | the 1-hop neighbourhood of the latte: its ingredients, plant, stores |
| **Path** | A chain of edges between two nodes | latte → blend → lot → farm |
| **Provenance** | Where a fact came from | `[05-ready-to-drink.md]` |
| **Stated vs inferred fact** | Read from a source, or derived by a rule | stated: latte uses blend; inferred: latte uses lot |
| **Entity resolution** | Deciding two names mean the same thing | "Huila Washed Caturra lot" = "Huila Washed Caturra" |
| **Property graph** | Graph model where nodes and edges carry key–value properties | Neo4j, Memgraph |
| **RDF graph** | Graph model of pure triples with global IDs | Wikidata, triple stores |

## 1. From sentences to triples

> "**Vanilla Dairy Latte** is a canned latte made from **Dark Fernhill Blend**, **Whole Milk** and **Vanilla Syrup**."

becomes

| Subject | Predicate | Object | Source |
| --- | --- | --- | --- |
| Vanilla Dairy Latte | inCategory | Canned Latte | 05-ready-to-drink.md |
| Vanilla Dairy Latte | uses | Dark Fernhill Blend | 05-ready-to-drink.md |
| Vanilla Dairy Latte | uses | Whole Milk | 05-ready-to-drink.md |
| Vanilla Dairy Latte | uses | Vanilla Syrup | 05-ready-to-drink.md |

One sentence, four facts, each one small, typed and traceable. Draw them and you get a graph:

```mermaid
graph LR
    VDL[Vanilla Dairy Latte] -->|uses| DFB[Dark Fernhill Blend]
    VDL -->|uses| WM[Whole Milk]
    VDL -->|uses| VS[Vanilla Syrup]
    VDL -->|inCategory| CL[Canned Latte]
    DFB -->|producedAt| FR[Fernhill Roastery]
    WM -->|containsAllergen| Milk
    AS[Amberline Syrups] -->|supplies| VS
    INC[INC-2026-07] -->|affects| VS
    PS[Café Pier Street] -->|sells| VDL
    OM[Café Old Mill] -->|sells| VDL
```

Now the multi-hop question from page 01 is a **walk**: start at *INC-2026-07*, follow `affects` to *Vanilla Syrup*, follow `uses` backwards to *Vanilla Dairy Latte*, follow `sells` backwards to the two cafés. The bridge entities aren't hidden in text any more; they are nodes on the path.

## 2. Two ways to model a graph

| | RDF / triple store | Property graph |
| --- | --- | --- |
| Unit | Triple (s, p, o) | Node and edge, each with properties |
| Identity | Global URIs, e.g. `wd:Q42` | Local IDs |
| Schema | RDFS / OWL ontology | Optional labels and constraints |
| Query language | SPARQL | Cypher, GQL |
| Strength | Standards, reasoning, linking across organisations | Developer-friendly, fast traversal |
| Examples | Wikidata, GraphDB, Apache Jena | Neo4j, Memgraph |

**Wikidata** is a large public example of the RDF style: it "consists mainly of items, each one having a label, a description and any number of aliases", identified like *Douglas Adams (Q42)*, and it records "not just statements, but also their sources" ([Wikidata](https://www.wikidata.org/wiki/Wikidata:Introduction)). That is provenance, the same idea as graphy's `[source.md]` tags.

**graphy uses neither database.** It keeps the graph in Python (networkx) and saves it as JSON, which is plenty for thousands of facts and keeps every line of the logic visible. It exports to RDF/OWL when you want standard tools. Section 6 covers when to move to a real graph database.

## 3. Provenance: every fact knows its source

A graph fact without a source can't be trusted or cited. In graphy, each fact carries either:

- a **source document**, for stated facts, or
- the **rule** that derived it and the **facts the rule used**, for inferred ones.

So any inferred fact can be traced down to documents. This is what lets GraphRAG answers cite sources (page 05), and what lets you audit the graph when something looks wrong.

## 4. Reasoning over the graph

Applying the ontology's rules repeatedly until nothing new appears is called computing the **fixpoint** (or **materialisation**). On Quillon's graph:

| | Facts |
| --- | --- |
| Stated (from documents and the taxonomy) | 100 |
| Inferred by rules and transitivity | 59 |
| Total | 159 |

The 59 new facts are things like "Hazelnut Oat Latte contains Tree Nuts" and "INC-2026-11 affects Vanilla Dairy Latte": true, useful and written nowhere. Lesson 4 breaks the count down by rule.

**Materialise or query-time?** You can store derived facts (fast queries, but they must be recomputed when data changes) or derive them when asked (always fresh, but slower). graphy materialises, because the graph is small and rebuilding takes milliseconds.

## 5. Entity resolution: the unglamorous hard part

The same thing gets different names: "Huila Washed Caturra", "Huila Washed Caturra lot", "the Huila lot". If you don't merge them, the graph splits into islands and paths break. Common techniques, from cheap to costly:

1. **Normalise**: lower case, strip accents and punctuation ("Café" = "Cafe").
2. **Alias tables**: known synonyms per entity (the same idea as a taxonomy's alt labels).
3. **Fuzzy string match** within the same type (graphy merges at ≥ 0.92 similarity, or when one name is the other plus extra words).
4. **Embedding similarity** of names plus descriptions.
5. **Ask an LLM** "are these the same?" for the hard leftovers.

Amazon's product graph work lists "synonym discovery" alongside taxonomy construction and knowledge extraction as core parts of building a product knowledge graph "for products of thousands of types" ([Dong et al., 2020, AutoKnow](https://arxiv.org/abs/2006.13473)).

## 6. When to use a real graph database

| Situation | Choose |
| --- | --- |
| Up to roughly 1 million facts, one process, learning or prototyping | In-memory (networkx) + JSON, like graphy |
| Embedded in an app, larger data, want a query language | An embedded graph or relational database (e.g. SQLite with recursive queries) |
| Many users, live updates, team tooling | A graph server (e.g. Neo4j: [Cypher manual](https://neo4j.com/docs/cypher-manual/current/introduction/)) |
| Cross-organisation data sharing, standards, OWL reasoning | An RDF triple store with SPARQL |

A path query in Cypher looks like this, for comparison:

```cypher
MATCH (i:Incident {name:'INC-2026-07'})-[:AFFECTS]->(x)<-[:USES*1..3]-(p:Product)<-[:SELLS]-(s:Store)
RETURN DISTINCT s.name
```

## Key terms

node · edge · triple · hop · path · neighbourhood · provenance · stated vs inferred · fixpoint / materialisation · entity resolution · RDF vs property graph · SPARQL · Cypher

## Sources

- Wikidata. *Introduction.* [wikidata.org](https://www.wikidata.org/wiki/Wikidata:Introduction)
- Dong et al. (2020). *AutoKnow: Self-Driving Knowledge Collection for Products of Thousands of Types.* [arXiv:2006.13473](https://arxiv.org/abs/2006.13473)
- W3C (2014). *RDF 1.1 Primer.* [w3.org/TR/rdf11-primer](https://www.w3.org/TR/rdf11-primer/)
- Neo4j. *Cypher manual: introduction.* [neo4j.com](https://neo4j.com/docs/cypher-manual/current/introduction/)
