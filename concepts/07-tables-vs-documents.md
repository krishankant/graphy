# 07 · Tables, documents, or both: where ontology-based GraphRAG fits

**[← 06 When GraphRAG helps](06-when-graphrag-helps.md)** · **[Concepts](README.md)**

> **The idea in one sentence.** For **documents** (PDF, DOCX, Markdown) an LLM has to *extract* the facts, so that's where GraphRAG does most of its work. **Tables** already hold facts, so you *map* them onto the ontology with code instead. The strongest systems do both and join them on the **same entities**.

## Words you'll meet

| Term | Plain meaning | In this course |
| --- | --- | --- |
| **Structured data** | Data already in rows and columns with fixed meanings | a product-recipe table in an ERP system |
| **Unstructured data** | Free text: reports, emails, manuals, PDFs | the 11 Markdown files in `data/docs/` |
| **Extraction** | An LLM reads text and writes out facts (triples) | `graphy extract` (lesson 5) |
| **Mapping** | Rules that turn each row of a table into facts, with no LLM involved | the example in section 3 |
| **R2RML** | The W3C standard language for mapping relational tables to RDF triples | – |
| **Virtual knowledge graph** | A graph view over a database: queries are translated to SQL, so the data is never copied | – |
| **Text-to-SQL** | An LLM writes a SQL query from a question | the right tool for "total", "average", "top 10" |
| **Backbone** | The part of the graph built from trusted structured data, which document facts attach to | – |
| **Document conversion** | Turning PDF/DOCX into clean text or Markdown before extraction | – |

## 1. Same goal, two ways in

A knowledge graph doesn't care where a fact came from: `Vanilla Dairy Latte —uses→ Vanilla Syrup` is the same triple whether a person typed it into a recipe table or a model read it in a PDF. What differs is **how the fact gets in** and **how much you can trust it**.

```mermaid
flowchart LR
    subgraph T["Tables (SQL, CSV, ERP, CRM)"]
        T1["rows and columns"] --> T2["mapping rules<br/>(code or R2RML)"]
    end
    subgraph D["Documents (PDF, DOCX, MD)"]
        D1["files"] --> D2["convert to text"] --> D3["LLM extraction<br/>guided by the ontology"] --> D4["validate, repair,<br/>resolve entities"]
    end
    O[("Ontology<br/>classes, relations, rules")]
    O -.checks.-> T2
    O -.guides and checks.-> D3
    T2 --> KG[("Knowledge graph<br/>one set of entities")]
    D4 --> KG
    KG --> INF["inference<br/>(rules add derived facts)"] --> Q["GraphRAG retrieval<br/>+ answer with sources"]
```

| | Tables | Documents |
| --- | --- | --- |
| How facts get in | mapping: deterministic code | extraction: an LLM call per chunk |
| Accuracy of the facts | as good as the database | limited by the model (lesson 5: F1 0.90 at best here) |
| Cost to add 1 million more records | cheap: run the mapping again | an LLM call per chunk, plus re-resolving entities |
| What the ontology does | gives business meaning; joins several databases | guides the extraction prompt; rejects bad facts |
| Main risk | the mapping goes stale when the schema changes | missed facts, invented facts, duplicate entities |

## 2. Documents: GraphRAG's home ground

GraphRAG was designed for text. Microsoft's paper builds "an entity knowledge graph from the source documents" with an LLM, and targets questions over "private text corpora" ([Edge et al., 2024](https://arxiv.org/abs/2404.16130)). Graphy follows the same path, adding an ontology to keep the extraction on track.

The file format only changes the **first step**:

| Format | Getting to clean text | Watch out for |
| --- | --- | --- |
| **Markdown / plain text** | nothing to do | – |
| **DOCX** | straightforward: headings, lists and tables are stored as structure | tracked changes, comments |
| **PDF (digital)** | needs a layout-aware converter | multi-column pages, headers and footers, **tables split across lines** |
| **PDF (scanned)** | needs OCR first | recognition errors become wrong entity names |

Open-source converters include [Docling](https://arxiv.org/abs/2408.09869), "powered by … AI models for layout analysis … and table structure recognition", and Microsoft's [MarkItDown](https://github.com/microsoft/markitdown), which converts PDF, Word and other files "to Markdown for use with LLMs". After conversion, everything from lesson 5 applies unchanged.

**A useful tip:** a table *inside* a PDF (a price list, an ingredient list) is structured data in disguise. If the converter keeps it as a real table, map its rows with code (section 3) instead of asking the model to extract them.

## 3. Tables: map, don't extract

A row in a recipes table *is* a fact. Asking an LLM to "extract" it would only add a chance of error. Instead, a few lines of code turn each row into a triple, and the ontology checks and extends the result.

Here's the idea with graphy's own classes, mapping two small tables:

```python
import csv, io

from graphy.app import App
from graphy.kg import KnowledgeGraph

RECIPES = """product,product_type,ingredient,ingredient_type
Vanilla Dairy Latte,Product,Vanilla Syrup,Ingredient
Vanilla Dairy Latte,Product,Whole Milk,Ingredient
Hazelnut Oat Latte,Product,Hazelnut Syrup,Ingredient
"""
INCIDENTS = """incident,affected_item
INC-2026-07,Vanilla Syrup
"""

app = App()
kg = KnowledgeGraph()
for row in csv.DictReader(io.StringIO(RECIPES)):          # one row -> one fact
    p = kg.add_entity(row["product"], row["product_type"])
    i = kg.add_entity(row["ingredient"], row["ingredient_type"])
    kg.add_fact(p, "uses", i, source="erp.recipes")
for row in csv.DictReader(io.StringIO(INCIDENTS)):
    inc = kg.add_entity(row["incident"], "Incident")
    kg.add_fact(inc, "affects", kg.resolve(row["affected_item"]), source="qms.incidents")

print("problems:", kg.validate(app.ontology))
for f in kg.infer(app.ontology):
    print("derived:", kg.sentence(f), "| rule:", f.rule)
print("\n".join(kg.explain(("inc-2026-07", "affects", "vanilla-dairy-latte"))))
```

Output:

```
problems: []
derived: INC-2026-07 affects Vanilla Dairy Latte | rule: incident-reaches-users
INC-2026-07 affects Vanilla Dairy Latte  (rule: incident-reaches-users)
  INC-2026-07 affects Vanilla Syrup  [qms.incidents]
  Vanilla Dairy Latte uses Vanilla Syrup  [erp.recipes]
```

**In plain words:**
- Each row became one fact, and the **source is the table name** (`erp.recipes`) instead of a file name.
- The ontology's rule joined **two different systems**: the quality team's incident table and the ERP's recipe table. Neither table says the latte is affected; the graph works it out and shows the proof.
- The ontology still checks the data. A bad row, such as a store "using" an ingredient, is rejected with a reason:

  ```
  ["Quillon Café Pier Street uses Vanilla Syrup: 'uses' needs a subject of type Product, got Store"]
  ```

In production, the mapping is usually written in **[R2RML](https://www.w3.org/TR/r2rml/)**, the W3C standard "for expressing customized mappings from relational databases to RDF datasets" (the simpler [Direct Mapping](https://www.w3.org/TR/rdb-direct-mapping/) turns each table into a class automatically). Virtual knowledge graph systems such as [Ontop](https://ontop-vkg.org/) go one step further: the data stays in the database, and graph queries are translated into SQL when they run.

### Where tables don't need a graph

Many questions about tables are **about numbers**: "total sales last month", "average delivery delay by supplier", "top 10 stores". A graph walk can't sum a column. Here **text-to-SQL** (the model writes the SQL query) is the right tool. It's a well-studied task with public benchmarks such as [Spider](https://arxiv.org/abs/1809.08887).

| Question about table data | Best tool |
| --- | --- |
| "Total revenue of canned lattes in November?" | text-to-SQL |
| "Which stores sell anything made from a recalled ingredient, at any depth?" | graph + rules |
| "Which suppliers do the CRM and the ERP each call by a different name?" | ontology + entity resolution |

### A real measurement: business context helps even over SQL

Sequeda, Allemang and Jacob built a benchmark from an enterprise insurance SQL database, plus "an ontology and mappings that define a knowledge graph" on top of it. They report that GPT-4 answering zero-shot "directly on SQL databases, achieves an accuracy of 16%", and that this "increases to 54% when questions are posed over a Knowledge Graph representation" of the same database ([Sequeda et al., 2023](https://arxiv.org/abs/2311.07509)). The data didn't change; the ontology added the business meaning that bare table and column names lack.

## 4. Both: the set-up most companies actually need

In real life, Quillon's products, recipes, suppliers and stores would live in databases, while incidents, supplier emails, audits and policies would live in documents. The best graph uses each source for what it's good at:

```mermaid
flowchart TB
    DB[("ERP / CRM tables")] -- "mapping: exact" --> BB["Backbone:<br/>products, recipes, suppliers, stores<br/>(ids, names, aliases)"]
    DOCS["PDF / DOCX / MD<br/>incidents, emails, policies"] -- "LLM extraction" --> EX["Document facts:<br/>incident affects X,<br/>supplier reported Y"]
    BB -- "entity names and aliases<br/>help link and resolve" --> EX
    BB --> KG[("One knowledge graph")]
    EX --> KG
    KG --> R["inference + GraphRAG"]
```

1. **Build the backbone from tables.** Entities, ids, names and aliases come from the systems of record. They're exact, and there are no duplicates to resolve.
2. **Extract only what exists only in text**: incidents, causes, decisions, risks.
3. **Link document facts to backbone entities.** The backbone's names and aliases make entity resolution much easier, because the extractor's "Amberline" can be matched to the known supplier "Amberline Syrups".

**Graphy's own numbers show why the backbone matters.** The graph built from the hand-checked facts (as reliable as table data) answered 7/11 questions in graph mode and 9/11 in hybrid mode. The graph the 4B model extracted from text alone answered 4/11. Its biggest gaps were **missing aliases and missing location facts**: exactly the kind of data a backbone from structured sources supplies.

## 5. Decision guide

```mermaid
flowchart TB
    A{"Where does the knowledge live?"} -->|"tables only"| B{"Are the questions mostly<br/>totals, filters, rankings?"}
    B -->|yes| S["Text-to-SQL<br/>(no graph needed)"]
    B -->|"no: chains of links,<br/>several databases"| M["Map tables onto an ontology<br/>(R2RML or code), then graph queries"]
    A -->|"documents only"| C{"Multi-hop or<br/>big-picture questions?"}
    C -->|no| R["Plain RAG<br/>(hybrid search, reranking)"]
    C -->|yes| G["Ontology-guided extraction<br/>+ GraphRAG (this course)"]
    A -->|"both"| H["Backbone from tables<br/>+ extraction from documents<br/>+ GraphRAG over one graph"]
```

| Your situation | Recommended |
| --- | --- |
| Tables only, numeric questions | text-to-SQL |
| Tables only, relationship questions across several systems | ontology + mapping (virtual or copied graph) |
| Documents only, answers in one passage | plain RAG |
| Documents only, multi-hop or "main themes" questions | ontology-guided GraphRAG |
| Tables **and** documents (the common enterprise case) | backbone from tables, extraction from documents, one graph |

## Key terms

structured vs unstructured data · extraction vs mapping · R2RML · direct mapping · virtual knowledge graph · text-to-SQL · document conversion · backbone · systems of record

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- W3C (2012). *R2RML: RDB to RDF Mapping Language.* [w3.org/TR/r2rml](https://www.w3.org/TR/r2rml/)
- W3C (2012). *A Direct Mapping of Relational Data to RDF.* [w3.org/TR/rdb-direct-mapping](https://www.w3.org/TR/rdb-direct-mapping/)
- Ontop: a virtual knowledge graph system. [ontop-vkg.org](https://ontop-vkg.org/)
- Sequeda, Allemang and Jacob (2023). *A Benchmark to Understand the Role of Knowledge Graphs on Large Language Model's Accuracy for Question Answering on Enterprise SQL Databases.* [arXiv:2311.07509](https://arxiv.org/abs/2311.07509)
- Yu et al. (2018). *Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task.* [arXiv:1809.08887](https://arxiv.org/abs/1809.08887)
- Auer et al. (2024). *Docling Technical Report.* [arXiv:2408.09869](https://arxiv.org/abs/2408.09869)
- Microsoft. *MarkItDown.* [github.com/microsoft/markitdown](https://github.com/microsoft/markitdown)
