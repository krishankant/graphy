# Lesson 1 · The problem: plain RAG on a real business question

**[← Course plan](../COURSE_PLAN.md)** · **Concept: [01 Why structure](../concepts/01-why-structure.md)** · **Next: [Lesson 2 →](02-taxonomy.md)**

> **In this lesson** you set up graphy, meet Quillon Coffee Co.'s documents, and watch plain vector RAG fail on a question any quality manager would ask on the day of an allergen incident.

## Words you'll meet

| Term | Plain meaning |
| --- | --- |
| **Corpus** | The set of documents the app answers from: here, `data/docs/` (11 short Markdown files) |
| **Chunk** | One retrievable piece: here, one paragraph (short one-liners are kept with the next paragraph) |
| **Top-k** | The number of most-similar chunks handed to the model (k = 4 by default) |
| **Context recall** | Of the facts an answer needs, the fraction that made it into the context the model sees |

## 1. Setup (10 minutes)

```bash
git clone https://github.com/krishankant/graphy.git && cd graphy
uv sync                       # Python 3.11+, installs networkx, rdflib, fastembed, httpx
uv run pytest -q              # 21 passed, offline: no model, no downloads
ollama pull qwen3.5:4b        # only needed from the lessons that generate answers
```

The first command that embeds text downloads the small `BAAI/bge-small-en-v1.5` embedding model (about 70 MB) once.

## 2. Meet Quillon Coffee Co.

The company's 11 documents live in `data/docs/`:

| File | What it says |
| --- | --- |
| `data/docs/01-coffee-farms.md` | four farms, their regions, certifications and the coffee lots they supply |
| `data/docs/02-ingredient-suppliers.md` | milk, oat base and syrups, and their allergens |
| `data/docs/03-facilities.md` | two roasteries and a canning plant, and where they are |
| `data/docs/04-whole-bean-and-ground.md` | five coffees: which lots go in, where they're roasted |
| `data/docs/05-ready-to-drink.md` | three cans: what goes in each |
| `data/docs/06-tea.md` | a tea made from coffee-cherry husks |
| `data/docs/07-stores.md` | which café or shop sells what |
| `data/docs/08-incident-2026-07-syrup.md` | a syrup cross-contact |
| `data/docs/09-incident-2026-09-frost.md` | a frost in the Huila coffee region |
| `data/docs/10-incident-2026-11-fernhill.md` | a roaster outage |
| `data/docs/11-allergen-policy.md` | what to do when an allergen is found |

Each document is about **one kind of thing**, the way real company documents are. Facts about one product are spread across several files. That is normal, and it's the root of the problem.

## 3. The question

It's 14 July. Amberline Syrups reports incident **INC-2026-07**: a vanilla syrup batch may contain undeclared tree nuts. The allergen policy says to tell every store that sells an affected product. So:

> **"Which stores sell a product affected by incident INC-2026-07?"**

The answer is *Quillon Café Pier Street* and *Quillon Café Old Mill*, through this chain:

```mermaid
flowchart LR
    I["INC-2026-07<br/><i>08-incident…md</i>"] -->|affects| VS["Vanilla Syrup"]
    VDL["Vanilla Dairy Latte<br/><i>05-ready-to-drink.md</i>"] -->|uses| VS
    PS["Café Pier Street<br/><i>07-stores.md</i>"] -->|sells| VDL
    OM["Café Old Mill<br/><i>07-stores.md</i>"] -->|sells| VDL
```

## 4. What plain RAG retrieves

```bash
uv run graphy ask "Which stores sell a product affected by incident INC-2026-07?" --mode rag --no-llm
```

`--no-llm` prints only what would be handed to the model. Real output:

```text
[09-incident-2026-09-frost.md#2]
Incident INC-2026-09: frost in Huila
The cooperative is prioritising existing contracts, but we should expect delayed and partial shipments. ...

[08-incident-2026-07-syrup.md#2]
Incident INC-2026-07: vanilla syrup cross-contact
Amberline has quarantined the rest of the batch and retrained its line staff. Our quality team is tracing every product made with batch V-0417.

[10-incident-2026-11-fernhill.md#2]
Incident INC-2026-11: Fernhill afterburner fault
Harbor Street Roastery does not have spare capacity to take over Fernhill's roasting during this period.

[10-incident-2026-11-fernhill.md#1]
Incident INC-2026-11: Fernhill afterburner fault
**Reported:** 3 November 2026 by our engineering team. ...
```

**What happened, in plain words:** the question contains the words *incident*, *affected* and *product*, so the retriever returned **the four chunks that look most like an incident**, three of them about the *wrong* incidents. The product sheet (which names the latte) and the store list (which names the cafés) don't look like the question at all, so they never made it into the top 4. Context recall for this question: **0 of 2**. No model, however clever, can answer from this.

**Doesn't a bigger k fix it?** Try it with `-k 8` and `-k 12`:

| k | Store paragraphs retrieved | The paragraph saying the latte uses vanilla syrup? |
| --- | --- | --- |
| 4 | none | no |
| 8 | Greenbasket (the wrong store) | no |
| 12 | Pier Street, Online Shop, Greenbasket (Old Mill still missing) | no |

Even with 12 of the corpus's 29 chunks, the link that connects the incident to the stores, *Vanilla Dairy Latte uses Vanilla Syrup*, never appears. More context also means more noise for the model to reason through, which is the job it does worst ([Liu et al., 2023](https://arxiv.org/abs/2307.03172)).

## 5. The same problem, measured

`graphy eval` runs all eleven questions in `data/questions.yaml` and reports context recall by question type. Plain RAG only, for now:

```bash
uv run graphy eval --modes rag
```

| Question type | Plain RAG (k=4) context recall |
| --- | --- |
| single-hop (3 questions) | 1.00 |
| **multi-hop (4)** | **0.50** |
| taxonomy (2) | 0.88 |
| aggregate (1) | 1.00 |
| global (1) | 0.67 |

Single-hop questions are fine. **Multi-hop questions lose half their facts before the model even starts.** The rest of the course fixes that, and lesson 8 measures every fix against this baseline.

## 🎬 Episode notes

- **Hook:** "It's allergen-incident day. Your AI assistant has every document. It still can't tell you which stores to call."
- **Demo:** the `--no-llm` output above; point at the three wrong incidents.
- **Visual:** the four-box chain diagram, with the two boxes RAG never found greyed out.

## Key terms

corpus · chunk · top-k · context recall · bridge entity · multi-hop question

## Sources

- Liu et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts.* [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
- Yang et al. (2018). *HotpotQA.* [arXiv:1809.09600](https://arxiv.org/abs/1809.09600)
