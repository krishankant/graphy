# Lesson 4 · Build the knowledge graph and let it reason

**[← Lesson 3](03-ontology.md)** · **Concept: [04 Knowledge graphs](../concepts/04-knowledge-graphs.md)** · **Next: [Lesson 5 →](05-extraction.md)**

> **In this lesson** you load Quillon's facts into a graph, run the ontology's rules until nothing new appears, and use the graph to answer questions by walking it: what does it know about a product, how are two things connected, and *why* does it believe a fact nobody wrote down.

## Words you'll meet

| Term | Plain meaning | Here |
| --- | --- | --- |
| **Gold graph** | The hand-checked set of facts, each with its source document | `data/gold.yaml` |
| **Stated fact** | Read from a document | *Hazelnut Oat Latte uses Morning Harbor Blend* `[05-ready-to-drink.md]` |
| **Inferred fact** | Derived by a rule, remembering which facts it used | *Hazelnut Oat Latte contains Tree Nuts* |
| **Fixpoint** | The point where running the rules again adds nothing | — |
| **Proof tree** | An inferred fact, the facts it came from, theirs, and so on down to documents | `graphy why` output |

## 1. Where the facts come from

`data/gold.yaml` lists 52 entities with their classes, and 90 facts, each tagged with its document:

```yaml
entities:
  - {name: Cooperativa Alto Huila, type: CoffeeFarm}
  - {name: Tree Nuts, type: Allergen, aliases: [tree nut, nuts]}
  - {name: INC-2026-09, type: Incident, aliases: [Huila frost, frost in Huila, frost]}
triples:
  - [Hazelnut Oat Latte, uses, Morning Harbor Blend, 05-ready-to-drink.md]
  - [INC-2026-09, affects, Huila Washed Caturra, 09-incident-2026-09-frost.md]
```

The **aliases** matter more than they look. They are how a question saying "the frost in Huila" finds the node *INC-2026-09* (lesson 6). In lesson 5 an LLM builds this file's equivalent from the documents, and is scored against it.

The taxonomy from lesson 2 joins in as 11 `Category` nodes linked by 10 `broader` facts, so the graph starts with **63 entities and 100 stated facts**.

## 2. The graph code: `graphy/kg.py`

Two dataclasses hold everything:

```python
@dataclass
class Entity:
    id: str          # "hazelnut-oat-latte": normalised name
    name: str        # "Hazelnut Oat Latte"
    type: str        # an ontology class
    aliases: list[str]

@dataclass
class Fact:
    s: str; r: str; o: str        # subject id, relation, object id
    source: str | None = None     # document, for stated facts
    rule: str | None = None       # rule name, for inferred facts
    because: list[list[str]] = ...  # the facts the rule used
```

`source`, `rule` and `because` are the **provenance**. They are why every answer later on can cite documents.

## 3. Reasoning: the rule engine in 25 lines

```python
def _apply(self, rule) -> list[Fact]:
    bindings = [({}, [])]                      # (variable values, facts used)
    for s, r, o in rule.body:                  # for each "if" pattern...
        nxt = []
        for env, used in bindings:
            for key in list(self.facts):       # ...try every fact with that relation
                fs, fr, fo = key
                if fr != r:
                    continue
                e2 = dict(env)
                if not _bind(e2, s, fs) or not _bind(e2, o, fo):
                    continue                   # clashes with a variable already set
                nxt.append((e2, used + [key]))
        bindings = nxt
    hs, hr, ho = rule.head                     # every surviving binding fires the rule
    ...
        f = self.add_fact(s, hr, o, rule=rule.name, because=used)
```

**In plain words:** start with no variables set. For the first `if` pattern, find every fact that fits it and remember the variable values each one implies. For the next pattern, keep only the combinations that agree with what's already set. Whatever survives every pattern is a way the rule fires. `infer()` repeats all rules, plus transitivity, until a full pass adds nothing: the **fixpoint**.

This is a naive join, fine for thousands of facts. Real engines (Datalog, OWL reasoners) add indexes and "semi-naive" evaluation, which only re-checks new facts.

## 4. Build it

```bash
uv run graphy build
```

```text
stated facts: 100, inferred: 59, entities: 63
   22 from category-inherits
    9 from transitive locatedIn
    9 from transitive broader
    7 from transitive uses
    7 from incident-reaches-users
    3 from allergen-inherits
    2 from outage-reaches-products
saved var/graph.json
```

**59 new facts, none written in any document.** The 9 incident facts (7 + 2) are the ones the quality team actually needs.

## 5. Ask the graph

**Everything about one product:**

```bash
uv run graphy facts "Vanilla Dairy Latte"
```

```text
Vanilla Dairy Latte (Material > Product)
    Vanilla Dairy Latte inCategory Canned Latte
    Vanilla Dairy Latte producedAt Larkmouth Canning Plant
    Quillon Café Pier Street sells Vanilla Dairy Latte
    Quillon Café Old Mill sells Vanilla Dairy Latte
    Vanilla Dairy Latte uses Dark Fernhill Blend
    Vanilla Dairy Latte uses Whole Milk
    Vanilla Dairy Latte uses Vanilla Syrup
  * INC-2026-07 affects Vanilla Dairy Latte
  * INC-2026-11 affects Vanilla Dairy Latte
  * Vanilla Dairy Latte containsAllergen Milk
  * Vanilla Dairy Latte inCategory Ready-to-Drink
  * Vanilla Dairy Latte inCategory All Products
  * Vanilla Dairy Latte uses Kerinci Wet-hulled
  * Vanilla Dairy Latte uses Huehue Washed Bourbon
  (* = inferred)
```

One look shows that this latte is hit by **two** incidents: the syrup cross-contact *and* the Fernhill outage, through its blend. Those facts live in four different documents.

**Why does the graph believe that?**

```bash
uv run graphy why INC-2026-11 affects "Quillon Cold Brew"
```

```text
INC-2026-11 affects Quillon Cold Brew  (rule: incident-reaches-users)
  INC-2026-11 affects Sidama Bloom  (rule: outage-reaches-products)
    INC-2026-11 affects Fernhill Roastery  [10-incident-2026-11-fernhill.md]
    Sidama Bloom producedAt Fernhill Roastery  [04-whole-bean-and-ground.md]
  Quillon Cold Brew uses Sidama Bloom  [05-ready-to-drink.md]
```

Read it bottom-up: the roastery is down; Sidama Bloom is roasted there, so it's affected; Cold Brew is steeped from Sidama Bloom, so it's affected too. **Two rules, three documents, every step cited.** This is the explainability a pile of text chunks can't give you.

**How are two things connected?**

```bash
uv run graphy path "Quillon Café Old Mill" "Sidama Highlands Union"
```

```text
  Quillon Café Old Mill sells Sidama Bloom  [07-stores.md]
  Sidama Bloom uses Sidama Natural Heirloom  [04-whole-bean-and-ground.md]
  Sidama Highlands Union supplies Sidama Natural Heirloom  [01-coffee-farms.md]
```

`path` uses networkx's shortest path over **stated** facts only, ignoring direction, so the chain is always made of things someone actually wrote.

## 6. See it

```bash
uv run graphy viz var/graph.html --inferred
```

This opens an interactive page (vis-network): nodes coloured by top-level class, stated facts in grey and inferred facts as red dashed lines. Drag *Vanilla Dairy Latte* and watch its two incident links follow.

## Exercises

1. Remove the `category-inherits` rule and rebuild. How many facts disappear? Which question in `data/questions.yaml` would now be harder?
2. Add a fact: *Greenbasket Markets sells Vanilla Dairy Latte*. Rebuild and run `facts "Greenbasket Markets"`. Nothing new is inferred. Why? (Hint: which rule mentions `sells`?) Write one that would make stores "affected".
3. `infer()` runs every rule against every fact on every pass. Count how many passes it takes (add a counter). Why does it need more than one?

## 🎬 Episode notes

- **Hook:** "No document says the frost affects the oat latte. The graph worked it out, and it can prove it."
- **Demo:** `graphy build` (59 new facts), then `graphy why` for the Cold Brew.
- **Visual:** the HTML graph with the red dashed inferred edges.

## Key terms

gold graph · entity · fact · provenance · stated vs inferred · rule engine · binding · fixpoint · proof tree · shortest path

## Sources

- NetworkX. *shortest_path.* [networkx.org](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.generic.shortest_path.html)
- W3C. *RDF 1.1 Primer* (triples and provenance). [w3.org/TR/rdf11-primer](https://www.w3.org/TR/rdf11-primer/)
