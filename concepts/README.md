# Concepts

**[← Course plan](../COURSE_PLAN.md)**

Seven pages that teach the ideas on their own, before any code. Each one opens with a one-sentence idea and a "words you'll meet" table, uses diagrams and worked examples, and ends with key terms and sources. Read a page before the lesson that uses it.

| # | Page | You'll learn | Lessons |
| --- | --- | --- | --- |
| 01 | [Why plain RAG needs structure](01-why-structure.md) | single-hop vs multi-hop vs global questions; bridge entities; "things, not strings" | 1 |
| 02 | [Taxonomy](02-taxonomy.md) | category trees, is-a, synonyms, inheritance, polyhierarchy, SKOS | 2 |
| 03 | [Ontology](03-ontology.md) | classes, relations, domain/range, rules, property chains, OWL, SHACL | 3 |
| 04 | [Knowledge graphs](04-knowledge-graphs.md) | triples, provenance, inference, entity resolution, RDF vs property graphs | 4, 5 |
| 05 | [GraphRAG](05-graphrag.md) | extraction, communities, local and global search, LightRAG, HippoRAG | 5, 6, 7 |
| 06 | [When GraphRAG helps](06-when-graphrag-helps.md) | a decision guide, costs, failure modes, measured results | 8 |
| 07 | [Tables, documents, or both](07-tables-vs-documents.md) | extraction vs mapping, R2RML, text-to-SQL, a backbone from tables | 5, 8 |

## Glossary

| Term | Meaning | Page |
| --- | --- | --- |
| Alternative label (altLabel) | A synonym for a concept | 02 |
| Backbone | The part of the graph built from trusted structured data, which document facts attach to | 07 |
| Bridge entity | A thing that links the hops of a multi-hop question but isn't named in it | 01 |
| Broader / narrower | Parent / child in a taxonomy | 02 |
| Class | A kind of thing in an ontology | 03 |
| Community | A group of graph nodes more connected to each other than to the rest | 05 |
| Competency question | A question an ontology must make answerable | 03 |
| Context recall | Fraction of the needed facts that reach the model's context | 01 |
| Domain / range | Allowed subject / object classes of a relation | 03 |
| Entity linking | Finding which graph nodes a question mentions | 05 |
| Entity resolution | Merging different names for the same thing | 04 |
| Fixpoint | When applying rules again adds no new facts | 04 |
| Global search | Answering from summaries of the whole graph | 05 |
| GraphRAG | Retrieval over a knowledge graph built from your documents | 05 |
| Inference | Deriving new facts with rules | 03, 04 |
| Is-a | The "is a kind of" relationship | 02 |
| Knowledge graph | Typed entities joined by named relationships | 04 |
| Local search | Answering from the graph neighbourhood of the question's entities | 05 |
| Mapping | Rules that turn table rows into facts, with no LLM | 07 |
| Multi-hop question | Needs facts that are only findable through other facts | 01 |
| Ontology | Classes, relations and rules of a domain | 03 |
| OWL | The W3C ontology language | 03 |
| Property chain | Rule shape "follow r1 then r2 ⇒ r3" | 03 |
| Provenance | Where a fact came from | 04 |
| R2RML | The W3C language for mapping relational tables to RDF | 07 |
| RDF | The W3C triple data model | 03, 04 |
| SHACL | The W3C language for validating graph data | 03 |
| SKOS | The W3C taxonomy format | 02 |
| Taxonomy | A tree of categories | 02 |
| Text-to-SQL | An LLM writes a SQL query from a question | 07 |
| Transitive | If A→B and B→C then A→C | 03 |
| Triple | One fact: subject, predicate, object | 04 |
| Virtual knowledge graph | A graph view over a database, queried without copying the data | 07 |
