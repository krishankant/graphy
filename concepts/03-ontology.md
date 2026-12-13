# 03 · Ontology: the rules of your world

**[← 02 Taxonomy](02-taxonomy.md)** · **[Concepts](README.md)** · **Next: [04 Knowledge graphs →](04-knowledge-graphs.md)**

> **The idea in one sentence.** An ontology describes *what kinds of things exist* in a domain, *how they are allowed to connect*, and *what follows* from those connections. It is the schema and the rule book of a knowledge graph.

## Words you'll meet

| Term | Plain meaning | Quillon example |
| --- | --- | --- |
| **Class** | A kind of thing | `CoffeeFarm`, `Product`, `Incident` |
| **Subclass** | A more specific kind (is-a, as in a taxonomy) | `CoffeeFarm` is a subclass of `Supplier` |
| **Instance** (individual) | One real thing of a class | *Cooperativa Alto Huila* is an instance of `CoffeeFarm` |
| **Relation** (property, predicate) | A named kind of connection | `supplies`, `uses`, `affects` |
| **Domain** | Which classes may be the *subject* of a relation | `supplies` needs a `Supplier` as subject |
| **Range** | Which classes may be the *object* | `supplies` needs an `Ingredient` as object |
| **Inverse** | The same link read backwards | `supplies` ↔ `suppliedBy` |
| **Transitive** | If A→B and B→C, then A→C | `uses`: a latte uses a blend that uses a lot, so the latte uses the lot |
| **Rule** (axiom) | "If these facts hold, this fact also holds" | If an incident affects X and a product uses X, the incident affects the product |
| **Inference** (reasoning) | Applying rules to derive new facts | — |
| **OWL** | The W3C standard language for ontologies | `owl:Class`, `owl:TransitiveProperty` |

## 1. Taxonomy vs ontology

| | Taxonomy | Ontology |
| --- | --- | --- |
| Relationships | One: is-a | Any you define: supplies, uses, affects… |
| Checks | None | Domain and range: is this fact even possible? |
| Reasoning | Inheritance down the tree | Inheritance **plus** transitivity, inverses and rules |
| Analogy | A supermarket's aisle signs | The supermarket's whole operating manual |

**Every ontology contains a taxonomy**: its class hierarchy. Quillon's starts like this:

```mermaid
flowchart TB
    Org[Organization] --> Sup[Supplier]
    Sup --> Farm[CoffeeFarm]
    Sup --> IS[IngredientSupplier]
    Mat[Material] --> Ing[Ingredient]
    Mat --> Prod[Product]
    Ing --> Lot[GreenCoffeeLot]
    Place --> Country & Region & Town & County
    SC[SalesChannel] --> Store & OnlineShop & Retailer
```

Then it adds **relations between classes**:

```mermaid
flowchart LR
    Sup[Supplier] -- supplies --> Ing[Ingredient]
    Prod[Product] -- uses --> Mat[Material]
    Prod -- producedAt --> Fac[Facility]
    SC[SalesChannel] -- sells --> Prod
    Inc[Incident] -- affects --> Mat
    Inc -- affects --> Fac
    Mat -- containsAllergen --> All[Allergen]
    Farm[CoffeeFarm] -- hasCertification --> Cert[Certification]
    Prod -- inCategory --> Cat[Category]
```

That last arrow is where the **taxonomy plugs into the ontology**: each product points at a node of the product tree.

## 2. Three jobs an ontology does

### 2.1 It catches nonsense (validation)

Domain and range turn "is this fact possible?" into a mechanical check. When an LLM extracts facts from text (lesson 5), some are wrong in ways a schema can catch:

| Extracted fact | Check | Verdict |
| --- | --- | --- |
| Oatwell Mills **supplies** Oat Base | IngredientSupplier ⊂ Supplier ✓, Ingredient ✓ | keep |
| Greenbasket Markets **supplies** Oat Base | Retailer is not a Supplier ✗ | reject: wrong subject type |
| Oat Base **tastes** Oatwell Mills | no relation called `tastes` ✗ | reject: not in the ontology |
| Oat Base **suppliedBy** Oatwell Mills | `suppliedBy` is the inverse of `supplies` | flip and keep (it's a duplicate here) |

The check uses the class hierarchy: `supplies` asks for a `Supplier`, and a `CoffeeFarm` is accepted because it *is a* Supplier.

### 2.2 It derives facts nobody wrote (inference)

Quillon's ontology has four rules plus three transitive relations:

| Rule | If | Then |
| --- | --- | --- |
| incident-reaches-users | incident *affects* X, product *uses* X | incident *affects* product |
| outage-reaches-products | incident *affects* facility F, product *producedAt* F | incident *affects* product |
| category-inherits | product *inCategory* C, C *broader* D | product *inCategory* D |
| allergen-inherits | product *uses* X, X *containsAllergen* A | product *containsAllergen* A |
| transitive `uses` | A *uses* B, B *uses* C | A *uses* C |

**Worked example.** The Huila frost report says only that the frost affects the *Huila Washed Caturra* lot. Step by step:

| Step | Fact | Came from |
| --- | --- | --- |
| 1 | INC-2026-09 affects Huila Washed Caturra | incident report |
| 2 | Morning Harbor Blend uses Huila Washed Caturra | product sheet |
| 3 | Hazelnut Oat Latte uses Morning Harbor Blend | RTD sheet |
| 4 | Hazelnut Oat Latte uses Huila Washed Caturra | transitive `uses` (2, 3) |
| 5 | **INC-2026-09 affects Hazelnut Oat Latte** | incident-reaches-users (1, 4) |

No document says the frost affects the latte. The ontology works it out, and it can show its working: `graphy why` prints exactly this proof (lesson 4).

### 2.3 It gives everyone one meaning (shared vocabulary)

An ontology is a contract between people and programs. "Supplier" means one thing to the buying team, the database, the LLM prompt and the dashboard. Large fields maintain shared ontologies for exactly this reason:

- **Gene Ontology** organises gene functions into three separate aspects (Molecular Function, Cellular Component, Biological Process) used across biological databases ([GO docs](https://geneontology.org/docs/ontology-documentation/)).
- **SNOMED CT** is described by its maintainers as "the most comprehensive, multilingual clinical healthcare terminology in the world", with more than 360,000 concepts in its International Edition ([SNOMED International](https://www.snomed.org/what-is-snomed-ct)).
- **schema.org** is the shared vocabulary websites use to describe products, events and organisations to search engines ([schema.org](https://schema.org/docs/full.html)).

## 3. Rules as property chains

Several of Quillon's rules have a special shape: walk one relation, then another, and the result is a third. *incident-reaches-users* is "follow `affects`, then follow `usedIn` backwards". In OWL 2 this is a **property chain axiom**:

```turtle
q:affects owl:propertyChainAxiom ( q:affects q:usedIn ) .
```

Read it as: *affects ∘ usedIn ⊑ affects*, meaning that whenever you can go `affects` then `usedIn`, you may go straight via `affects`. graphy detects which rules have this shape and exports them this way, so a standard OWL reasoner can apply them too. Rules that don't fit a chain need a rule language such as [SWRL](https://www.w3.org/Submission/SWRL/) or a Datalog engine; graphy's small engine handles both kinds.

## 4. The standard formats

| Standard | What it's for | Reference |
| --- | --- | --- |
| **RDF** | Facts as subject–predicate–object triples with global IDs (URIs) | [RDF 1.1 Primer](https://www.w3.org/TR/rdf11-primer/) |
| **RDFS** | Basic schema: classes, subclasses, domain, range | (in the RDF primer) |
| **OWL 2** | Richer ontologies: transitivity, inverses, property chains, disjointness | [OWL 2 Primer](https://www.w3.org/TR/owl2-primer/) |
| **SHACL** | Validation shapes: "every Product must have exactly one producedAt" | [SHACL](https://www.w3.org/TR/shacl/) |
| **SKOS** | Taxonomies and thesauri | [SKOS Reference](https://www.w3.org/TR/skos-reference/) |

Quillon's ontology lives in a readable YAML file (`data/ontology.yaml`), and `graphy ontology export` turns it into OWL Turtle that you can open in **Protégé**, Stanford's free ontology editor ([protege.stanford.edu](https://protege.stanford.edu/)).

**An important difference.** OWL makes the *open-world assumption*: a missing fact is unknown, not false, and domain/range are used to *infer types* rather than reject facts. Business systems usually want the *closed-world* behaviour (reject what doesn't fit), which is SHACL's job. graphy's checker behaves like SHACL: it rejects.

## 5. Designing an ontology: a method

1. **Write the questions first** ("competency questions"). Quillon's: *which products does an incident affect? which stores must we call? which allergens are in a store's range?*
2. **List the nouns** in those questions; they become classes. **List the verbs**; they become relations.
3. **Give every relation a domain and range.** If you can't, the relation is too vague.
4. **Add only the rules your questions need.** Each rule should answer a competency question in fewer hops.
5. **Test it against real data** (`graphy ontology check`), then against an LLM's extraction (lesson 5).

| Pitfall | Symptom | Fix |
| --- | --- | --- |
| Too detailed | Nobody (and no LLM) can populate it | Cut classes your questions never use |
| Relations without domain/range | Checks catch nothing | Constrain every relation |
| Classes that are really values | `RedProduct`, `BlueProduct` | Use an attribute or a category instead |
| Rules that fire everywhere | Thousands of useless derived facts | Make rules specific; measure how many each derives |

## Key terms

ontology · class · subclass · instance · relation · domain · range · inverse · transitive · rule / axiom · inference · property chain · RDF · OWL · SHACL · open vs closed world · competency questions

## Sources

- W3C (2012). *OWL 2 Web Ontology Language Primer.* [w3.org/TR/owl2-primer](https://www.w3.org/TR/owl2-primer/)
- W3C (2014). *RDF 1.1 Primer.* [w3.org/TR/rdf11-primer](https://www.w3.org/TR/rdf11-primer/)
- W3C (2017). *Shapes Constraint Language (SHACL).* [w3.org/TR/shacl](https://www.w3.org/TR/shacl/)
- W3C Member Submission (2004). *SWRL: A Semantic Web Rule Language.* [w3.org/Submission/SWRL](https://www.w3.org/Submission/SWRL/)
- Gene Ontology Consortium. *Ontology documentation.* [geneontology.org](https://geneontology.org/docs/ontology-documentation/)
- SNOMED International. *What is SNOMED CT?* [snomed.org](https://www.snomed.org/what-is-snomed-ct)
- Stanford. *Protégé.* [protege.stanford.edu](https://protege.stanford.edu/)
