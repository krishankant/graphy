# Lesson 5 · Extract the graph with an LLM

**[← Lesson 4](04-knowledge-graph.md)** · **Concepts: [04 Knowledge graphs](../concepts/04-knowledge-graphs.md), [05 GraphRAG](../concepts/05-graphrag.md)** · **Next: [Lesson 6 →](06-local-search.md)**

> **In this lesson** you have a small local model (qwen3.5:4b) read the eleven documents and build the graph itself, guided by the ontology. You'll score it against the hand-checked gold graph, see exactly what kinds of mistakes it makes, and watch the ontology catch and repair them. Along the way: two bugs in our own pipeline, found only by reading the output.

## Words you'll meet

| Term | Plain meaning |
| --- | --- |
| **Extraction** | An LLM turning text into entities and facts |
| **Schema-guided extraction** | Giving the model the ontology's classes and relations, so it can only use those |
| **Precision** | Of the facts it extracted, how many are right |
| **Recall** | Of the facts in the documents (the gold graph), how many it found |
| **F1** | One number combining both: 2·P·R / (P + R) |
| **Repair** | Fixing a rejected fact using the ontology instead of throwing it away |
| **Gleaning** | A second round: show the model what it extracted and ask what it missed |

## 1. The pipeline: `graphy/extract.py`

```mermaid
flowchart LR
    D[document] --> P["prompt =<br/>ontology classes + relations<br/>+ category list + document"]
    P --> M[LLM, JSON mode]
    M --> V{"validate each fact<br/>against the ontology"}
    V -->|fits| K[(graph)]
    V -->|backwards, or object not declared| R[repair]
    R --> K
    V -->|doesn't fit| X[rejected, with reason]
    K --> G["gleaning round:<br/>'MANY facts were missed…'"]
    G --> M
```

The prompt is built **from the ontology file**, so changing `ontology.yaml` changes what the model is asked for:

```text
Entity types (use the most specific one that fits):
- Organization: A company, cooperative or group.
- Supplier (a kind of Organization): Sells us something we make products from.
- CoffeeFarm (a kind of Supplier): Grows green coffee.
...
Relations (subject type -> object type):
- supplies: Supplier -> Ingredient
- uses: Product -> Material
...
For inCategory, the object must be one of these product categories: Single-Origin Coffee, Blend, ...

Reply as JSON:
{"entities": [{"name": "...", "type": "..."}],
 "facts": [{"subject": "...", "relation": "...", "object": "..."}]}
```

## 2. Run 1: strict (the ontology only rejects)

```bash
uv run graphy extract --strict
```

```text
kept 48 facts, rejected 31, repaired 0, merged 4 names
vs gold: precision 0.979, recall 0.522, f1 0.681 (47 of 90 gold facts found, 48 extracted)
```

**Almost everything it keeps is right (precision 0.98), but it finds only half the facts.** Reading the rejections shows why:

| Rejected fact | Ontology's reason | What the model did |
| --- | --- | --- |
| Huila Sunrise **sells** Quillon Café Pier Street | `sells` needs a subject of type SalesChannel, got Product | wrote the fact **backwards**: 19 store facts lost this way |
| Whole Milk **containsAllergen** milk | 'milk' was not listed as an entity | used an allergen without **declaring** it |
| Sidama Highlands Union **supplies** Sidama Cascara | needs an object of type Ingredient, got Product | **mistyped** Sidama Cascara as a product |
| Quillon **containsAllergen** milk | needs a subject of type Material, got Organization | over-read the allergen *policy* as a fact |

Every one of these would have gone straight into an unvalidated graph. "Huila Sunrise sells Quillon Café Pier Street" would have made a coffee into a shop.

## 3. Bug hunt: our scorer was wrong

The first version of this run reported **precision 0.73**. Reading the "wrong" list showed facts like:

```text
wrong:  huila-sunrise uses Huila Washed Caturra lot
```

That fact is correct. The model wrote "Huila Washed Caturra **lot**", the extractor rightly merged it with "Huila Washed Caturra", but the **scorer** looked names up by exact alias and didn't. The fix: the scorer resolves names with the same matcher the extractor uses (`_fuzzy`). Precision went from 0.73 to 0.98, with no change in the model's work, only in our measurement of it.

> **Rule:** a scorer must match names the way the system under test does, or it measures the matcher instead of the system. Read the "wrong" list before you believe a score.

## 4. Run 2: let the ontology repair

Two repairs, both justified by the ontology itself:

| Repair | When | Why it's safe |
| --- | --- | --- |
| **Flip** | the fact fails the domain/range check, and the *reversed* fact passes | the schema says only one direction is possible |
| **Type from range** | the object wasn't declared, the relation's range is exactly one class, and the subject fits the domain | the range says what the object must be: this is how OWL uses `rdfs:range` to infer types |

```python
st, ot = kg.entities[sid].type, kg.entities[oid].type
problems = onto.check(st, r, ot)
if problems and repair and not onto.check(ot, r, st):
    sid, oid = oid, sid                      # only the other direction fits: flip it
    report.repaired.append(f"{s} {r} {o}: flipped to {o} {r} {s} (only that direction fits)")
```

```bash
uv run graphy extract
```

```text
kept 69 facts, rejected 10, repaired 21, merged 4 names
  repaired: Whole Milk containsAllergen milk: created 'milk' as Allergen (from the range of containsAllergen)
  repaired: Huila Sunrise sells Quillon Café Pier Street: flipped to Quillon Café Pier Street sells Huila Sunrise (only that direction fits)
  ...
vs gold: precision 0.971, recall 0.744, f1 0.843
```

**Recall 0.52 → 0.74, precision unchanged.**

### Bug hunt 2: three bad repairs

The first version of the repairs scored F1 0.81, an improvement. Reading every `repaired:` and `merged:` line found three that were wrong:

| Bad repair | Cause | Guard added |
| --- | --- | --- |
| "Quillon Cold Brew" **merged into** the category "Cold Brew" | name matching ignored types | only merge when one type is a subclass of the other |
| "Incident INC-2026-07" **created as an Organization** | the fact was backwards; range typing ran first | only type from range when the subject fits the domain |
| "GreenCoffeeLot" **created as a thing** | the model put a class name where an entity goes | never create an entity named like a class |

The F1 had gone *up* while the graph got *worse* in ways the score didn't see: the product Quillon Cold Brew had vanished into a category, along with every fact about it. Both "bug hunts" were found the same way, by reading lines, not numbers.

## 5. Run 3: gleaning

Even after repairs, the model simply **left out whole relations**. For `04-whole-bean-and-ground.md` it listed every `uses` and `producedAt`, and not one `inCategory`. For the farms it declared "Huila region" and "Colombia" as entities, then never connected them.

Microsoft's GraphRAG paper meets the same problem with **self-reflection**: "After entities are extracted from a chunk, we provide the extracted entities back to the LLM, prompting it to 'glean' any entities that it may have missed", continuing with the message that "MANY entities were missed in the last extraction" ([Edge et al., 2024](https://arxiv.org/abs/2404.16130)). They also found chunk size matters: GPT-4 "extracted almost twice as many entity references when the chunk size was 600 tokens than when it was 2400." graphy's version walks the relations one by one:

```python
def glean_prompt(first: dict, onto: Ontology) -> str:
    rels = ", ".join(r for r in onto.relations if r != "broader")
    return f"""Here is what you extracted from the document so far:
{json.dumps(first, indent=1)}

MANY facts were missed in the last extraction. Read the document again and go through
each relation in turn ({rels}). List ONLY facts that are stated in the document and
missing above, plus any new entities they need. ..."""
```

```bash
uv run graphy extract --gleanings 1
```

```text
kept 79 facts, rejected 27, repaired 21, merged 4 names
vs gold: precision 0.962, recall 0.844, f1 0.899 (76 of 90 gold facts found, 79 extracted)
```

| Run | Precision | Recall | F1 | LLM calls |
| --- | --- | --- | --- | --- |
| strict | 0.979 | 0.522 | 0.681 | 11 |
| + repairs | 0.971 | 0.744 | 0.843 | 11 (same replies, re-validated) |
| + 1 gleaning round | 0.962 | 0.844 | **0.899** | up to 22 |

The gleaning round's rejections show one more instructive confusion: the model typed Morning Harbor Blend as `Blend` and the lattes as `Canned Latte`. Those are **taxonomy categories, not ontology classes**: the difference lesson 3 is built on. The validator rejected them (`unknown type 'Blend'`), and because the same entities were already declared correctly in round 1, nothing was lost.

**An operational lesson from this run.** The first attempt at gleaning hung for two hours: in JSON mode, the small model kept generating without stopping. `OllamaLLM` now caps every reply at 2,048 tokens (`num_predict`) and times out after 300 s. A capped reply that is cut off is invalid JSON, so it is rejected cleanly instead of blocking the run.

## 6. What's still missing, and why it matters

| Still missed or wrong | Effect in lesson 8 |
| --- | --- |
| all 3 facts about **INC-2026-07** (the model wrote "Incident INC-2026-07" without declaring it) | the allergen question can't even find the incident |
| every **locatedIn** fact for farms and regions | "which country is Finca Las Brisas in?" has no path |
| no **aliases** at all ("frost in Huila" was hand-written in the gold graph) | the frost question links to the bare region "Huila", which has no facts |
| invented: *INC-2026-11 affects Harbor Street Roastery* (the document says Harbor Street *lacks capacity to help*) | a wrong "affected" list for the outage |

An F1 of 0.90 sounds good. Lesson 8 shows that the **missing 10% decides several questions**, because GraphRAG depends on specific facts and names being present.

## Exercises

1. Add `"aliases": [...]` to the extraction JSON shape and ask the model for "other names the document uses". Rebuild and re-run lesson 8's eval on the extracted graph.
2. Split each document into paragraphs before extracting (smaller chunks, as the GraphRAG paper suggests). Does recall rise? How many more LLM calls does it cost?
3. Write a rule that would have caught *INC-2026-11 affects Harbor Street Roastery*. (Hint: you can't, from the schema alone. Why not? What *would* catch it?)

## 🎬 Episode notes

- **Hook:** "A 4-billion-parameter model on a laptop builds our knowledge graph. The ontology catches its mistakes, and two of ours."
- **Demo:** `extract --strict`, then `extract`, then `--gleanings 1`: the F1 table.
- **Visual:** the backwards "Huila Sunrise sells Pier Street" fact, flipped by the schema.

## Key terms

extraction · schema-guided extraction · precision · recall · F1 · validation · repair · range typing · gleaning / self-reflection · output cap

## Sources

- Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*, section on entity extraction and self-reflection. [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- W3C. *RDF Schema: rdfs:range* (types inferred from range). [RDF 1.1 Primer](https://www.w3.org/TR/rdf11-primer/)
