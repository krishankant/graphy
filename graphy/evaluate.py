"""Measure, don't assume: does the graph actually help, and on which questions?

Two scores per question and mode:
- context recall: how many of the required facts made it into the context the
  model is shown. No LLM needed, so it is cheap and repeatable.
- answer correct: the model's answer mentions every required item and none of
  the trap items. Needs a model.
"""
from __future__ import annotations

from dataclasses import dataclass


def mentions(text: str, item: str) -> bool:
    return item.lower() in text.lower()


def context_recall(context: str, must: list[str]) -> float:
    return sum(mentions(context, m) for m in must) / len(must) if must else 1.0


def final_answer(answer: str) -> str:
    """The text after the last 'Answer:' line, if the model wrote one.

    Scoring only this line matters for trap items: "the Hazelnut Oat Latte does
    NOT contain milk" mentions the trap but is right.
    """
    idx = answer.rfind("Answer:")
    return answer[idx + len("Answer:"):] if idx >= 0 else answer


def is_correct(answer: str, must: list[str], must_not: list[str]) -> bool:
    final = final_answer(answer)
    return all(mentions(final, m) for m in must) and not any(mentions(final, m) for m in must_not)


@dataclass
class Row:
    qid: str
    kind: str
    mode: str
    recall: float
    words: int
    correct: bool | None = None
    answer: str = ""


def summarise(rows: list[Row]) -> str:
    modes = sorted({r.mode for r in rows}, key=["rag", "graph", "hybrid", "global"].index)
    kinds = ["single-hop", "multi-hop", "taxonomy", "aggregate", "global"]
    have_answers = any(r.correct is not None for r in rows)
    lines = ["| kind | " + " | ".join(modes) + " |", "| --- |" + " --- |" * len(modes)]
    for kind in kinds + ["ALL"]:
        cells = []
        for m in modes:
            rs = [r for r in rows if r.mode == m and (kind == "ALL" or r.kind == kind)]
            if not rs:
                cells.append("–")
                continue
            rec = sum(r.recall for r in rs) / len(rs)
            cell = f"recall {rec:.2f}"
            if have_answers:
                ok = sum(bool(r.correct) for r in rs)
                cell += f", correct {ok}/{len(rs)}"
            cells.append(cell)
        if any(c != "–" for c in cells):
            lines.append(f"| {kind} | " + " | ".join(cells) + " |")
    words = {m: round(sum(r.words for r in rows if r.mode == m) /
                      max(1, sum(r.mode == m for r in rows))) for m in modes}
    lines.append("| avg context words | " + " | ".join(str(words[m]) for m in modes) + " |")
    return "\n".join(lines)
