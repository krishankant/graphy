# Lesson 2 · Build a taxonomy

**[← Lesson 1](01-the-problem.md)** · **Concept: [02 Taxonomy](../concepts/02-taxonomy.md)** · **Next: [Lesson 3 →](03-ontology.md)**

> **In this lesson** you write Quillon's product taxonomy as a small YAML tree, load it in about 100 lines of Python, use it to navigate, recognise synonyms and answer "is-a" questions, and export it to the W3C SKOS standard.

## Words you'll meet

| Term | Plain meaning | Here |
| --- | --- | --- |
| **Concept** | A box in the tree | `cold-brew` |
| **prefLabel / altLabel** | Official name / synonyms | "Ready-to-Drink" / "RTD", "canned drinks" |
| **Ancestors / descendants** | Everything above / below a concept | ancestors of Cold Brew: Ready-to-Drink, All Products |
| **Mention** | A place in some text where a concept's name or synonym appears | "canned drinks" in a question |

## 1. The file: `data/taxonomy.yaml`

```yaml
name: Quillon product taxonomy
root:
  id: all-products
  label: All Products
  children:
    - id: coffee
      label: Coffee
      children:
        - id: whole-bean
          label: Whole Bean Coffee
          alt: [beans, whole beans]
          children:
            - id: single-origin
              label: Single-Origin Coffee
              alt: [single origin, single-estate]
            - id: blend
              label: Blend
              alt: [coffee blend, house blend]
        - id: ground
          label: Ground Coffee
          alt: [ground, pre-ground, filter coffee]
    - id: ready-to-drink
      label: Ready-to-Drink
      alt: [RTD, canned drinks, cans]
      ...
```

**Design choices, and why:**

| Choice | Reason |
| --- | --- |
| Level 2 splits by *form* (whole bean, ground; cold brew, latte) and level 3 by *origin* (single-origin, blend) | One dimension per level keeps siblings from overlapping |
| A stable `id` separate from the `label` | Labels get renamed; ids are what other data points at |
| Synonyms live on the concept | So every tool (search, linking, extraction) uses the same list |
| Cascara goes under *Herbal Tea*, with "cascara" as a synonym | The polyhierarchy choice from the concept page: one home, the other name as an alias |

## 2. The code: `graphy/taxonomy.py`

The loader walks the YAML tree and records each concept's parent and children:

```python
def walk(node: dict, parent: str | None) -> None:
    c = Concept(node["id"], node["label"], list(node.get("alt", [])), parent)
    if c.id in concepts:
        raise ValueError(f"duplicate concept id {c.id!r}")
    concepts[c.id] = c
    for child in node.get("children", []):
        c.children.append(child["id"])
        walk(child, c.id)
```

Everything else follows from parent links:

| Method | What it does | In plain words |
| --- | --- | --- |
| `ancestors(id)` | follow `parent` until the root | "what is this a kind of?" |
| `descendants(id)` | recurse into `children` | "what kinds of this are there?" |
| `is_a(id, ancestor)` | is `ancestor` among the ancestors? | inheritance check |
| `path(id)` | ancestors, reversed, joined with `>` | a breadcrumb |
| `find_mentions(text)` | find labels and synonyms in text, longest first | the start of entity linking |

`find_mentions` matches whole words, allows a plural `s`/`es`, and lets a longer name claim its span first, so "whole bean coffees" finds *Whole Bean Coffee* and not just "beans".

## 3. Try it

```bash
uv run graphy taxonomy show
```

```text
All Products
├── Coffee
│   ├── Whole Bean Coffee  (also: beans, whole beans)
│   │   ├── Single-Origin Coffee  (also: single origin, single-estate)
│   │   └── Blend  (also: coffee blend, house blend)
│   └── Ground Coffee  (also: ground, pre-ground, filter coffee)
├── Ready-to-Drink  (also: RTD, canned drinks, cans)
│   ├── Cold Brew  (also: cold-brew coffee)
│   └── Canned Latte  (also: latte, iced latte)
└── Tea
    └── Herbal Tea  (also: tisane, infusion, cascara)
```

Recognise categories in a customer's words:

```bash
uv run graphy taxonomy find "do you have canned drinks or single origin beans?"
```

```text
Ready-to-Drink         All Products > Ready-to-Drink
Single-Origin Coffee   All Products > Coffee > Whole Bean Coffee > Single-Origin Coffee
Whole Bean Coffee      All Products > Coffee > Whole Bean Coffee
```

"canned drinks" (a synonym) mapped to *Ready-to-Drink*; "single origin" to *Single-Origin Coffee*; and "beans", the leftover word, to *Whole Bean Coffee*. A search box built on this would show the right shelves for a question that uses none of the official names.

## 4. Export to the standard: SKOS

```bash
uv run graphy taxonomy export > var/taxonomy.ttl
```

```turtle
q:cold-brew a skos:Concept ;
    skos:altLabel "cold-brew coffee"@en ;
    skos:broader q:ready-to-drink ;
    skos:inScheme q:product-taxonomy ;
    skos:prefLabel "Cold Brew"@en .
```

`to_skos()` uses `rdflib` to emit one `skos:Concept` per box, with `broader`/`narrower` both ways and `hasTopConcept` for the root. Any SKOS tool (taxonomy managers, search engines, Protégé) can now read Quillon's tree.

## 5. Where the taxonomy goes next

In lesson 4, each concept becomes a **Category node** in the knowledge graph, joined by `broader` edges, and each product points at its category with `inCategory`. A rule then makes every product a member of every broader category. That is how "List all the whole bean coffees" gets answered, even though no document uses the phrase.

## Exercises

1. Add a *Decaf* concept. Where does it go? (Hint: is decaf a *form* or a *process*? If neither level fits, that's a sign you need a second dimension.)
2. Add "iced coffee" as a synonym. Which concept does it belong to? Run `taxonomy find "iced coffee"` before and after.
3. Look up Coffee in [Google's product taxonomy](https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt). How deep does it go, and how would you map Quillon's tree onto it?

## 🎬 Episode notes

- **Hook:** "Your customers say 'cans'. Your database says 'Ready-to-Drink'. A taxonomy is the translator."
- **Demo:** `taxonomy show`, then `taxonomy find` with a messy customer sentence.
- **Visual:** Google's taxonomy line for coffee next to the one for coffee tables: why names need a tree.

## Key terms

taxonomy · concept · prefLabel · altLabel · ancestors · descendants · is-a · mention · SKOS

## Sources

- W3C. *SKOS Reference.* [w3.org/TR/skos-reference](https://www.w3.org/TR/skos-reference/)
- Google. *Product taxonomy file.* [google.com/basepages/producttype](https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt)
