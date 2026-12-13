# 02 · Taxonomy: sorting things into a tree

**[← 01 Why structure](01-why-structure.md)** · **[Concepts](README.md)** · **Next: [03 Ontology →](03-ontology.md)**

> **The idea in one sentence.** A taxonomy is a tree of categories, broad at the top and narrow at the bottom, where every child *is a kind of* its parent. That gives you three things for free: navigation (go up and down), inheritance (whatever is true of "coffee" is true of "single-origin coffee"), and a shared vocabulary (everyone calls it the same thing).

## Words you'll meet

| Term | Plain meaning | Quillon example |
| --- | --- | --- |
| **Concept** (or category, node) | One box in the tree | *Cold Brew* |
| **Broader / narrower** | Parent / child in the tree | *Ready-to-Drink* is broader than *Cold Brew* |
| **Is-a** | The relationship every parent–child link means | Cold Brew **is a** Ready-to-Drink |
| **Preferred label** | The official name of a concept | "Ready-to-Drink" |
| **Alternative label** (synonym) | Other names people use for it | "RTD", "canned drinks", "cans" |
| **Leaf** | A concept with no children | *Herbal Tea* |
| **Polyhierarchy** | When something belongs under two parents | Cascara: a coffee by-product *and* a herbal tea |
| **Classification** | Deciding which concept a thing belongs to | Huila Sunrise → *Single-Origin Coffee* |
| **SKOS** | The W3C standard format for taxonomies | `skos:broader`, `skos:altLabel` |

## 1. The oldest idea in organising knowledge

You have used taxonomies all your life:

- **Biology.** Carl Linnaeus's *Systema Naturae* (1735) sorted living things into kingdom, class, order, genus and species ([Wikipedia](https://en.wikipedia.org/wiki/Systema_Naturae)). A cat is a felid, is a carnivore, is a mammal.
- **Libraries.** The Dewey Decimal Classification puts every book into numbered classes and sub-classes ([OCLC](https://www.oclc.org/en/dewey.html)).
- **Shops.** Google publishes the product taxonomy that online shops use to categorise what they sell in Google's shopping listings ([Google Merchant Center](https://support.google.com/merchants/answer/6324436)). The current version (2021-09-21) has **5,595 categories, up to 7 levels deep**. Coffee sits at `Food, Beverages & Tobacco > Beverages > Coffee` ([the full list](https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt)).

## 2. What a taxonomy looks like

Quillon's product taxonomy (`data/taxonomy.yaml`):

```mermaid
flowchart TB
    A[All Products] --> C[Coffee]
    A --> R["Ready-to-Drink<br/><i>also: RTD, canned drinks</i>"]
    A --> T[Tea]
    C --> W["Whole Bean Coffee<br/><i>also: beans</i>"]
    C --> G["Ground Coffee<br/><i>also: filter coffee</i>"]
    W --> S[Single-Origin Coffee]
    W --> B[Blend]
    R --> CB[Cold Brew]
    R --> CL["Canned Latte<br/><i>also: latte</i>"]
    T --> H["Herbal Tea<br/><i>also: tisane, cascara</i>"]
```

Every arrow means **"has a kind called"**; read upwards, it means **"is a kind of"**.

## 3. What a taxonomy gives you

### 3.1 Navigation: up and down

- **Up (generalise):** a customer searching "canned drinks" should see Cold Brew *and* the lattes. Go up from each product until you reach the concept they asked about.
- **Down (specialise):** "show me everything in Whole Bean Coffee" means *Whole Bean Coffee* plus all its descendants: *Single-Origin Coffee* and *Blend*.

### 3.2 Inheritance: say it once

If a rule holds for a category, it holds for everything below it. "Ready-to-Drink products must be kept below 5 °C" applies to Cold Brew and Canned Latte without repeating it.

**Worked example.** Is *Huila Sunrise* a whole bean coffee?

| Step | Fact | Where it comes from |
| --- | --- | --- |
| 1 | Huila Sunrise is in *Single-Origin Coffee* | the product sheet |
| 2 | *Single-Origin Coffee* is narrower than *Whole Bean Coffee* | the taxonomy |
| ∴ | Huila Sunrise is a whole bean coffee | derived: nobody wrote this sentence |

This is exactly the "category question" plain RAG struggles with: the product sheet never says "whole bean".

### 3.3 One vocabulary: synonyms

People say "RTD", "cans" and "canned drinks" for the same thing. A taxonomy gives each concept **one preferred label** and lists the **alternative labels**. Search, tagging and entity linking all map every synonym to the same concept, so "canned drinks" in a question finds the *Ready-to-Drink* node.

## 4. Designing a good taxonomy

| Rule | Why | Bad → better |
| --- | --- | --- |
| **Every link is is-a** | Otherwise inheritance lies | *Coffee → Roasters* (a roaster is not a coffee) → move *Roasters* to a different tree |
| **Siblings don't overlap** | Each item has one obvious home | *Whole Bean / Dark Roast* (a dark-roast whole bean fits both) → split by one dimension at a time |
| **One dimension per level** | Mixing "form" and "origin" at one level creates overlaps | Level 2 = form (whole bean, ground); level 3 = origin (single-origin, blend) |
| **Names are unambiguous** | "Coffee" can mean a drink or a table | Google's taxonomy has both `Beverages > Coffee` and `Furniture > Tables > Accent Tables > Coffee Tables` |
| **Not too deep, not too flat** | Too deep: nobody can classify; too flat: no navigation | 3–6 levels is typical; Google's goes to 7 |

### Polyhierarchy: when the tree isn't enough

Cascara is the dried husk of the coffee cherry. Is it *Coffee* or *Tea*? It comes from the coffee plant but is brewed and sold as a herbal tea. Options:

1. **Pick one home** and add the other name as a synonym (Quillon's choice: *Herbal Tea*, with "cascara" as an alt label).
2. **Allow two parents** (polyhierarchy). SKOS allows it, but every tool that assumes a tree breaks.
3. **Split the dimension**: a *product-type* tree and a separate *plant-source* tree, with each product tagged in both.

When you keep needing option 2 or 3, you have outgrown a taxonomy: you need typed relationships, not just is-a. That is an **ontology** (next page).

## 5. The standard format: SKOS

W3C's **Simple Knowledge Organization System** ([SKOS Reference](https://www.w3.org/TR/skos-reference/)) is the standard way to publish a taxonomy so other tools can read it:

```turtle
q:cold-brew a skos:Concept ;
    skos:prefLabel "Cold Brew"@en ;
    skos:altLabel  "cold-brew coffee"@en ;
    skos:broader   q:ready-to-drink ;
    skos:inScheme  q:product-taxonomy .
```

`graphy taxonomy export` writes Quillon's taxonomy in exactly this form (lesson 2).

## 6. Where taxonomies stop

A taxonomy only knows one relationship: **is-a**. It can't say that a latte *uses* a blend, that a farm *supplies* a lot, or that an incident *affects* a syrup. For that you need named, typed relationships with rules: an ontology.

## Key terms

taxonomy · concept · broader / narrower · is-a · preferred / alternative label · leaf · polyhierarchy · inheritance · SKOS

## Sources

- W3C (2009). *SKOS Simple Knowledge Organization System Reference.* [w3.org/TR/skos-reference](https://www.w3.org/TR/skos-reference/)
- Google. *Google product category* (Merchant Center help) [support.google.com](https://support.google.com/merchants/answer/6324436), and the [full taxonomy file](https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt) (version 2021-09-21; category count and depth counted from the file)
- OCLC. *Dewey Decimal Classification.* [oclc.org](https://www.oclc.org/en/dewey.html)
- *Systema Naturae.* [Wikipedia](https://en.wikipedia.org/wiki/Systema_Naturae)
