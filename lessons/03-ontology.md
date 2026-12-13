# Lesson 3 · Design an ontology

**[← Lesson 2](02-taxonomy.md)** · **Concept: [03 Ontology](../concepts/03-ontology.md)** · **Next: [Lesson 4 →](04-knowledge-graph.md)**

> **In this lesson** you design Quillon's ontology from the questions the business needs answered, write it as YAML (classes, relations with domain and range, rules), check real data against it, and export it to OWL for standard tools.

## Words you'll meet

| Term | Plain meaning | Here |
| --- | --- | --- |
| **Competency question** | A question the ontology must make answerable; the design starts here | "Which stores sell a product affected by an incident?" |
| **Class / subclass** | A kind of thing / a more specific kind | `CoffeeFarm` ⊂ `Supplier` ⊂ `Organization` |
| **Domain / range** | Allowed subject / object types of a relation | `sells`: `SalesChannel` → `Product` |
| **Rule** | If-then over facts, with `?variables` | `?i affects ?x` and `?p uses ?x` ⇒ `?i affects ?p` |
| **Property chain** | A rule of the shape "follow r1 then r2 ⇒ r3" | OWL 2's `owl:propertyChainAxiom` |

## 1. Start from questions, not from things

| # | Competency question | Nouns → classes | Verbs → relations |
| --- | --- | --- | --- |
| 1 | Which products does an incident affect? | Incident, Product | affects, uses |
| 2 | Which stores must we call? | Store | sells |
| 3 | Which allergens are in a store's range? | Allergen | containsAllergen |
| 4 | Which certified farms feed a product? | CoffeeFarm, Certification | supplies, hasCertification |
| 5 | What happens if a roastery goes down? | Facility | producedAt |
| 6 | Which products are in a category? | Category | inCategory, broader |

Anything that answers none of these questions stays out. That's why there is no `Employee`, `Price` or `Customer` class: no question needs one yet.

## 2. The classes

```bash
uv run graphy ontology show
```

```text
Classes (is-a):
  Organization
  Organization > Supplier
  Organization > Supplier > CoffeeFarm
  Organization > Supplier > IngredientSupplier
  SalesChannel
  SalesChannel > Store
  SalesChannel > OnlineShop
  SalesChannel > Retailer
  Facility
  Place > Country | Region | County | Town
  Material
  Material > Ingredient
  Material > Ingredient > GreenCoffeeLot
  Material > Product
  Allergen
  Certification
  Incident
  Category
```

**The design decision that does the most work: `Material`.** A latte uses a blend (a `Product`), which uses a lot (an `Ingredient`). If `uses` pointed only at `Ingredient`, "a product made from another product" couldn't be said at all. Making both `Product` and `Ingredient` kinds of `Material` lets `uses` chain through products, and lets one rule cover both.

**Why `Retailer` is a `SalesChannel` and not an `Organization`:** Greenbasket is a company, but in *Quillon's* questions it only ever *sells*. An ontology models a domain for a purpose, not the whole truth.

## 3. The relations

```yaml
relations:
  supplies:   {domain: [Supplier], range: [Ingredient], inverse: suppliedBy}
  uses:       {domain: [Product], range: [Material], inverse: usedIn, transitive: true}
  producedAt: {domain: [Product], range: [Facility], inverse: produces}
  locatedIn:  {domain: [Organization, Facility, Place, SalesChannel], range: [Place], transitive: true}
  sells:      {domain: [SalesChannel], range: [Product], inverse: soldAt}
  affects:    {domain: [Incident], range: [Material, Facility, Supplier], inverse: affectedBy}
  inCategory: {domain: [Product], range: [Category], inverse: hasProduct}
  broader:    {domain: [Category], range: [Category], inverse: narrower, transitive: true}
  # ... plus hasCertification, containsAllergen, reportedBy, involvesAllergen
```

| Field | What it buys you |
| --- | --- |
| `domain`, `range` | Validation: a fact like *Greenbasket supplies Oat Base* is rejected |
| `inverse` | Facts can be read and written in either direction; extraction can fold "X suppliedBy Y" into "Y supplies X" |
| `transitive` | A latte that uses a blend that uses a lot also uses the lot |

## 4. The rules

```yaml
rules:
  - name: incident-reaches-users
    explain: "If an incident affects something, it affects every product that uses it."
    if: [["?i", affects, "?x"], ["?p", uses, "?x"]]
    then: ["?i", affects, "?p"]
  - name: outage-reaches-products
    if: [["?i", affects, "?f"], ["?p", producedAt, "?f"]]
    then: ["?i", affects, "?p"]
  - name: category-inherits
    if: [["?p", inCategory, "?c"], ["?c", broader, "?d"]]
    then: ["?p", inCategory, "?d"]
  - name: allergen-inherits
    if: [["?p", uses, "?x"], ["?x", containsAllergen, "?a"]]
    then: ["?p", containsAllergen, "?a"]
```

Each rule maps to a competency question: rules 1 and 2 to question 1, rule 3 to question 6, rule 4 to question 3. Words starting with `?` are variables. A rule fires for every way of filling in the variables that makes all its `if` facts true.

## 5. The checker: `Ontology.check`

```python
def check(self, subj_type, rel, obj_type) -> list[str]:
    r = self.relations.get(rel)
    if r is None:
        return [f"unknown relation '{rel}'"]
    problems = []
    if not any(self.is_subclass(subj_type, d) for d in r.domain):
        problems.append(f"'{rel}' needs a subject of type {'/'.join(r.domain)}, got {subj_type}")
    if not any(self.is_subclass(obj_type, c) for c in r.range):
        problems.append(f"'{rel}' needs an object of type {'/'.join(r.range)}, got {obj_type}")
    return problems
```

`is_subclass` walks up the class tree, so a `CoffeeFarm` passes where a `Supplier` is required. This is the taxonomy idea from lesson 2, applied to types.

Check every hand-written fact in `data/gold.yaml`:

```bash
uv run graphy ontology check
```

```text
OK: all 100 facts fit the ontology
```

(90 facts from the documents plus 10 `broader` links from the taxonomy.) Change one line of `gold.yaml` to `[Greenbasket Markets, supplies, Oat Base, ...]` and run it again:

```text
Greenbasket Markets supplies Oat Base: 'supplies' needs a subject of type Supplier, got Retailer
```

## 6. Export to OWL

```bash
uv run graphy ontology export > var/quillon.ttl
```

Classes become `owl:Class` with `rdfs:subClassOf`; relations become `owl:ObjectProperty` with `rdfs:domain`, `rdfs:range`, `owl:inverseOf` and `owl:TransitiveProperty`; a domain or range with several classes becomes an `owl:unionOf`. Every one of the four rules has the property-chain shape, so each is exported as an OWL 2 axiom:

```turtle
q:affects a owl:ObjectProperty ;
    rdfs:domain q:Incident ;
    rdfs:range [ a owl:Class ;
            owl:unionOf ( q:Material q:Facility q:Supplier ) ] ;
    owl:propertyChainAxiom ( q:affects q:usedIn ),
        ( q:affects q:produces ) .

q:containsAllergen a owl:ObjectProperty ;
    owl:propertyChainAxiom ( q:uses q:containsAllergen ) .
```

**How `rule_as_chain` works, in plain words:** start at the rule's subject variable (`?i`). Find an `if` fact that touches it. If you leave it forwards, add the relation (`affects`), and if you leave it backwards, add its inverse (`usedIn`). Move to the variable at the other end and repeat. If you use up every `if` fact and land on the rule's object variable (`?p`), the rule is a chain.

Open `var/quillon.ttl` in [Protégé](https://protege.stanford.edu/) to browse the class tree, or run an OWL reasoner over it.

## Exercises

1. Add a `Price` relation from `Product` to a number. Which competency question would justify it? (If none, don't add it.)
2. Write a rule: *if an incident involves an allergen and affects a product, that product must be relabelled*. What new class or relation do you need?
3. Make `sells` require a `Store` only. Which gold facts fail now? Is that what you want?

## 🎬 Episode notes

- **Hook:** "An ontology is the rule book. Watch it reject a fact before it poisons your AI."
- **Demo:** break one gold fact, run `ontology check`; then show the OWL export of a rule.
- **Visual:** the relations diagram from the concept page, with `Material` highlighted.

## Key terms

competency question · class · subclass · domain · range · inverse · transitive · rule · property chain · OWL · validation

## Sources

- W3C. *OWL 2 Primer.* [w3.org/TR/owl2-primer](https://www.w3.org/TR/owl2-primer/)
- Stanford. *Protégé.* [protege.stanford.edu](https://protege.stanford.edu/)
