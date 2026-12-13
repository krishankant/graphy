# Lesson 8 · Evaluate, then ship

**[← Lesson 7](07-global-search.md)** · **Concept: [06 When GraphRAG helps](../concepts/06-when-graphrag-helps.md)** · **[Course plan](../COURSE_PLAN.md)**

> **In this lesson** you measure everything the course built against plain RAG on the same 11 questions with the same local model, read the failures one by one, and finish with a checklist for applying taxonomy, ontology and GraphRAG to your own data.

## Words you'll meet

| Term | Plain meaning |
| --- | --- |
| **Context recall** | Fraction of the required facts present in what the model is shown |
| **Answer correct** | The final `Answer:` line names every required item and none of the trap items |
| **Trap item** | A plausible wrong answer: e.g. the oat latte for "which drinks contain milk?" |
| **Equal budget** | Comparing modes at similar context size, so "more text" isn't mistaken for "better method" |

## 1. The test set: `data/questions.yaml`

Eleven questions, written *before* the results, across five kinds:

```yaml
- id: q05
  kind: multi-hop
  question: Which stores sell a product affected by incident INC-2026-07?
  must: [Pier Street, Old Mill]
  must_not: [Greenbasket, Online Shop]
```

**How answers are scored, and a lesson in scoring.** The first scorer checked the whole answer for trap items. It marked *"the Hazelnut Oat Latte does NOT contain milk"* wrong, because it mentions the trap. Now the model ends with an `Answer:` line, and only that line is scored (`evaluate.final_answer`). Read the answers behind a score before trusting it.

## 2. Run it

```bash
uv run graphy eval                       # context recall only: free, no model
uv run graphy eval --answers -v          # + answers from qwen3.5:4b
uv run graphy eval --answers --modes rag -k 8     # plain RAG with twice the chunks
```

## 3. Results (qwen3.5:4b, temperature 0, one run)

### Correct answers

| Question kind | Plain RAG k=4 | Plain RAG k=8 | GraphRAG local | Hybrid (graph + k=4 text) | GraphRAG global |
| --- | :-: | :-: | :-: | :-: | :-: |
| single-hop (3) | 3/3 | 3/3 | 3/3 | 3/3 | – |
| **multi-hop (4)** | **0/4** | **0/4** | **2/4** | **3/4** | – |
| taxonomy (2) | 1/2 | 2/2 | 1/2 | 2/2 | – |
| aggregate (1) | 0/1 | 0/1 | 1/1 | 1/1 | – |
| global (1) | 0/1 | 0/1 | 0/1 | 0/1 | **1/1** |
| **all (11)** | **4/11** | **5/11** | **7/11** | **9/11** | 1/1 |
| context recall | 0.77 | 0.88 | 0.91 | 0.97 | 1.00 |
| avg context words | 157 | 323 | 364 | 523 | 419 |

### Per question

| # | kind | question | RAG k=4 | graph | hybrid | graph, **LLM-built** |
| --- | --- | --- | :-: | :-: | :-: | :-: |
| q01 | single-hop | Which country is Finca Las Brisas in? | ✓ | ✓ | ✓ | ✗ |
| q02 | single-hop | Where is Sidama Bloom roasted? | ✓ | ✓ | ✓ | ✓ |
| q03 | single-hop | What does Oatwell Mills supply? | ✓ | ✓ | ✓ | ✓ |
| q04 | multi-hop | Which products are affected by the frost in Huila? | ✗ | ✓ | ✓ | ✗ |
| q05 | multi-hop | Which stores sell a product affected by incident INC-2026-07? | ✗ | ✓ | ✓ | ✗ |
| q06 | multi-hop | Which products can't be made while Fernhill Roastery is shut? | ✗ | ✗ | ✗ | ✗ |
| q07 | multi-hop | Which Fairtrade-certified farm grows coffee used in the Hazelnut Oat Latte? | ✗ | ✗ | ✓ | ✓ |
| q08 | aggregate | Which allergens are in the products sold at Quillon Café Pier Street? | ✗ | ✓ | ✓ | ✗ |
| q09 | taxonomy | Which ready-to-drink products contain milk? | ✓ | ✗ | ✓ | ✗ |
| q10 | taxonomy | List all the whole bean coffees. | ✗ | ✓ | ✓ | ✓ |
| q11 | global | What are the main supply risks facing Quillon right now? | ✗ | ✗ | ✗ | ✗ (global mode: ✓) |

## 4. What the numbers say, and what they don't

**1. Multi-hop is where the graph earns its place.** Plain RAG got none of the four multi-hop questions, **even at k=8**, where its context was as large as the graph's (323 vs 364 words) and held 75% of the required facts. Having the facts somewhere in the text wasn't enough; the model had to chain them across loose paragraphs, and it didn't. On q04 it named *Huila Sunrise* and *Morning Harbor Blend*, the two products whose paragraphs mention the Huila lot directly, and missed the ground coffee and the latte that are one more step away. On q07 it answered "You don't know." The graph hands it the chain already joined, often as a single inferred fact.

**2. Hybrid was the best mode overall (9/11).** Graph facts for the connections, text for the details and the wording. That is a common production pattern, and here it fixed both graph-only failures it could reach (q07, q09).

**3. Retrieval is no longer the bottleneck; the 4B model is.** GraphRAG local had context recall 1.00 on every multi-hop question and still got two wrong:
- **q07:** with the exact four-fact path in context, it added the *other* Fairtrade farm from the neighbourhood.
- **q09:** it said all three cans contain milk; the context says only the Vanilla Dairy Latte does.
- **q06** failed in **every** mode, and the reason is the question. The graph says the outage *affects* four products. All modes reasoned that only the two roasted *at* Fernhill "can't be made", treating Cold Brew and the Vanilla latte as merely affected. A reader could argue either way. Lesson: write evaluation questions in the ontology's own terms ("affected by"), or accept that you're also testing interpretation.

**4. A graph is only as good as its extraction.** On the graph qwen3.5:4b built itself (lesson 5, F1 0.90), GraphRAG fell to **4/11, the same as plain RAG**. The causes, from lesson 5:
- the INC-2026-07 document's facts never made it in, so q05 can't find the incident;
- no aliases, so "the frost in Huila" links to the bare region *Huila*, which has no facts (q04);
- no `locatedIn` facts, so there's no path to Guatemala (q01).

An F1 of 0.90 hides that the **missing 10% is exactly the facts these questions need**. In practice: curate the graph. Review rejected facts, add aliases, and spot-check the facts your key questions depend on.

**5. Global questions need global search.** Only map-reduce over community reports named all three incidents. It also merged two of them into one false sentence (lesson 7).

**Caveats, stated plainly.** 11 questions, one model, one run at temperature 0; the questions and the gold graph were written by the course author; the corpus is small, so plain RAG at k=8 already sees over a quarter of it. Treat this as a worked demonstration of *how to measure*, not as a benchmark. Published evaluations of GraphRAG-style systems ([Edge et al., 2024](https://arxiv.org/abs/2404.16130); [Gutiérrez et al., 2024](https://arxiv.org/abs/2405.14831)) use much larger datasets.

## 5. Shipping checklist: doing this on your own data

| Step | Do | Course lesson |
| --- | --- | --- |
| 1 | Write 20–50 **competency questions** real users ask, including multi-hop and "list all…" ones | 3, 8 |
| 2 | Measure **plain RAG first**. If it already answers them, stop: you don't need a graph | 1, 8 |
| 3 | Build a **taxonomy** from the categories people already use, with synonyms | 2 |
| 4 | Design the **smallest ontology** that answers the questions: classes, relations with domain/range, a few rules | 3 |
| 5 | Hand-build a **gold graph** for a sample of documents: your extraction test set | 4 |
| 6 | **Extract** with the ontology in the prompt; validate, repair, glean; score against gold; read every rejection | 5 |
| 7 | **Curate**: add aliases, fix the facts your key questions depend on | 5, 8 |
| 8 | Serve **hybrid** local search by default; add global search if users ask "big picture" questions | 6, 7 |
| 9 | Show **evidence chains** with every answer | 6 |
| 10 | Re-run the eval on every change: new documents, new ontology version, new model | 8 |

## Exercises

1. Run the eval with a larger model (`--model gemma4:12b` or any model you have). Which failures in section 4.3 disappear? Which in 4.4 don't, and why can't a better *answering* model fix those?
2. Rephrase q06 as "Which products are affected while Fernhill Roastery is shut?" and re-run. Does every mode agree now?
3. Add five questions about your own work domain to `questions.yaml`, with `must` and `must_not`, *before* building anything. Which mode do you predict wins each?

## 🎬 Episode notes

- **Hook:** "Is GraphRAG worth it? Here are the numbers: the wins, the ties, and the one where it lost."
- **Demo:** `graphy eval --answers`; then the LLM-built graph scoring 4/11 and why.
- **Visual:** the per-question grid, with the LLM-built column revealed last.

## Key terms

context recall · answer correctness · trap item · final-answer scoring · equal budget · hybrid retrieval · extraction ceiling · curation

## Sources

- Edge et al. (2024). [arXiv:2404.16130](https://arxiv.org/abs/2404.16130)
- Gutiérrez et al. (2024). *HippoRAG.* [arXiv:2405.14831](https://arxiv.org/abs/2405.14831)
- Liu et al. (2023). *Lost in the Middle.* [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
